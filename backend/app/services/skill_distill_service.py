# -*- coding: utf-8 -*-
"""Distill a cluster of conversations into a reusable skill.

Given a cluster of work_history rows (questions + answers), use the
configured LLM to extract:
  - skill name (short, action-oriented)
  - label (display)
  - description (1-2 sentences)
  - suggestion (a sample prompt that triggers this skill)
  - summary (what the skill does)
  - needs (optional list of required tools/capabilities)

The result is appended to the admin.skills array in the settings.
"""
import json
import re
from typing import Dict, List, Optional

import httpx

from app.services.settings_service import SettingsService, DISTILL_SKILL
from app.services.qa_service import QAService  # for resolve_model_config + httpx dispatch


DISTILL_PROMPT = (
    "You are analyzing a cluster of real user conversations with a "
    "Z-code assistant to extract a REUSABLE SKILL.\n\n"
    "Below are {n} example exchanges (question -> answer):\n\n"
    "{examples}\n\n"
    "Based on these examples, output a single JSON object describing "
    "the skill that the assistant should be able to perform:\n"
    "{{\n"
    '  "id": "kebab-case-id",\n'
    '  "name": "verb_noun_form",\n'
    '  "label": "Display Label",\n'
    '  "description": "One or two sentences explaining the skill.",\n'
    '  "suggestion": "A sample user prompt that would trigger this skill.",\n'
    '  "summary": "What the skill does internally.",\n'
    '  "needs": ["optional", "tool", "list"]\n'
    "}}\n\n"
    "Rules:\n"
    "- id must be unique and kebab-case (lowercase, hyphens)\n"
    "- name must be a short verb_noun (e.g. generate_report, lookup_policy)\n"
    "- label is human-readable, max 30 chars\n"
    "- description max 200 chars\n"
    "- suggestion is a realistic user prompt, 1-2 sentences\n"
    "- needs is an empty list unless the skill clearly needs tools\n"
    "- Output ONLY the JSON object, no prose."
)


def _find_distill_skill(db) -> Optional[Dict]:
    """Look for a skill with id=distill-conversations (or matching name)
    in admin.skills. Returns None if not found, in which case callers
    fall back to the bundled DISTILL_SKILL constant."""
    try:
        admin = SettingsService.get_admin_settings(db) or {}
    except Exception:
        admin = {}
    skills = admin.get("skills") or []
    for s in skills:
        if not isinstance(s, dict):
            continue
        sid = (s.get("id") or "").lower()
        sname = (s.get("name") or "").lower()
        if sid in ("distill-conversations", "distill_conversations", "distill"):
            return s
        if sname in ("distill_skill", "distill-skill", "distill"):
            return s
    return None


def _build_examples(conversations: List[Dict], max_chars: int = 4000) -> str:
    out = []
    used = 0
    for c in conversations:
        q = (c.get("question") or "").strip()
        a = (c.get("answer") or "").strip()
        if not q:
            continue
        block = f"Q: {q[:300]}\nA: {a[:600]}"
        if used + len(block) > max_chars:
            break
        out.append(block)
        used += len(block)
    return "\n\n".join(out)


def _extract_json(text: str) -> Optional[Dict]:
    """Robustly extract a JSON object from a model response."""
    if not text:
        return None
    # Try direct parse
    try:
        return json.loads(text)
    except Exception:
        pass
    # Find the first {...} block (greedy)
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _slug(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")[:60] or "skill"


async def distill_skill_from_cluster(
    db,
    label: str,
    conversations: List[Dict],
    *,
    timeout: float = 60.0,
) -> Dict:
    """Call the configured LLM to distill a skill from the cluster.

    Returns the proposed skill dict (NOT yet saved to admin.skills).
    The router saves it after admin confirmation.
    """
    if not conversations:
        return {"error": "no conversations in cluster"}

    examples = _build_examples(conversations)
    if not examples:
        return {"error": "could not build examples"}

    # Prefer the admin-configured distill skill suggestion. Fall back
    # to the bundled DISTILL_SKILL constant if no admin skill exists.
    skill = _find_distill_skill(db)
    # Prefer the longer distill_prompt field if the admin set one;
    # fall back to the short suggestion. Final fallback: bundled
    # DISTILL_PROMPT.
    template = None
    if skill:
        template = skill.get("distill_prompt") or skill.get("suggestion")
    if not template:
        template = DISTILL_PROMPT
    prompt = template.format(n=len(conversations), examples=examples)

    # Resolve LLM config (uses admin settings -> env var fallback)
    from app.routers.settings_router import resolve_model_config
    from app.database.connection import SessionLocal
    try:
        with SessionLocal() as _s:
            cfg = resolve_model_config(_s, "default")
    except Exception:
        cfg = {
            "baseUrl": "",
            "apiKey": "",
            "modelName": "default",
        }

    base = (cfg.get("baseUrl") or "").strip()
    if not base:
        return {"error": "no model configured"}

    headers = {"Content-Type": "application/json"}
    if cfg.get("apiKey"):
        headers["Authorization"] = "Bearer " + cfg["apiKey"]

    payload = {
        "model": cfg.get("modelName") or "default",
        "messages": [
            {"role": "system", "content": "You extract reusable skills from conversation examples. Output only valid JSON."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }

    # OpenAI-compatible chat completions endpoint
    url = base.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = url + "/chat/completions"

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(url, json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
    except Exception as e:
        return {"error": "model call failed: " + str(e)}

    content = ""
    try:
        content = data["choices"][0]["message"]["content"]
    except Exception:
        return {"error": "unexpected model response", "raw": str(data)[:500]}

    skill = _extract_json(content)
    if not skill:
        return {"error": "model did not return JSON", "raw": content[:500]}

    # Normalize fields
    if not skill.get("id"):
        skill["id"] = _slug(skill.get("name") or label)
    if not skill.get("name"):
        skill["name"] = (label or "skill").replace(" ", "_")[:40]
    if not skill.get("label"):
        skill["label"] = (label or skill["name"])[:30]
    if not skill.get("description"):
        skill["description"] = ""
    if not skill.get("suggestion"):
        skill["suggestion"] = ""
    if not skill.get("summary"):
        skill["summary"] = skill.get("description", "")
    if not isinstance(skill.get("needs"), list):
        skill["needs"] = []

    # Mark provenance
    skill["__source"] = "distilled"
    skill["__cluster_label"] = label
    skill["__sample_size"] = len(conversations)
    return skill


def save_distilled_skill(db, skill: Dict) -> Dict:
    """Append a distilled skill to the admin.skills array.

    Skips if an existing skill already has the same id.
    """
    admin = SettingsService.get_admin_settings(db) or {}
    skills = list(admin.get("skills") or [])
    skill_id = skill.get("id")
    if not skill_id:
        raise ValueError("skill missing id")

    if any(s.get("id") == skill_id for s in skills):
        return {"skipped": True, "reason": "skill id already exists", "id": skill_id}

    # Strip provenance markers before saving (start with __)
    clean = {k: v for k, v in skill.items() if not k.startswith("__")}
    skills.append(clean)
    admin["skills"] = skills
    SettingsService.upsert_admin_settings(db, "global", admin)
    return {"skipped": False, "id": skill_id, "saved": clean}
