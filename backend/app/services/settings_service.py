# -*- coding: utf-8 -*-
"""Settings service for admin-facing tunability and clean operator UX."""
from __future__ import annotations

import uuid
from typing import Dict
from sqlalchemy.orm import Session

from app.models.settings import AdminSettings, OperatorPreference
from app.models.user import User
from app.services.auth_service import AuthService


DISTILL_SKILL = {
    "id": "distill-conversations",
    "name": "distill_skill",
    "label": "Distill Conversations to Skill",
    "description": "Internal skill used by the analytics page's Distill button. Given a cluster of similar real conversations, extract a reusable skill definition (id/name/label/description/suggestion/summary/needs).",
    "suggestion": (
        "You are the Z-code skill-distillation expert. Below are {n} real user conversation samples.\n\n"
        "Task: Identify a REUSABLE business capability (something users repeatedly ask for) and extract it as a new skill.\n\n"
        "=== Conversation samples ===\n"
        "{examples}\n\n"
        "=== Requirements ===\n"
        "1. id must be kebab-case (lowercase, hyphens) and unique among existing skills.\n"
        "2. name must be snake_case verb_noun (e.g. generate_report, query_policy).\n"
        "3. label is human-readable, <= 30 chars.\n"
        "4. description is 1-2 sentences explaining what the skill does, <= 200 chars.\n"
        "5. suggestion is a realistic user prompt (in Chinese) that triggers this skill.\n"
        "6. summary is the internal LLM-facing spec: steps, tools, output format.\n"
        "7. needs is a list of required tools/capabilities (e.g. [kb_search, code_exec]); empty list if none.\n\n"
        "=== Output format ===\n"
        "Output ONLY a single JSON object with keys: id, name, label, description, suggestion, summary, needs.\n"
        "No prose, no markdown fences, no explanations."
    ),
    "summary": "From N similar user conversations, identify high-frequency business patterns and output a structured skill description (id/name/label/description/suggestion/summary/needs).",
    "needs": ["llm_chat_completions"],
}

DEFAULT_OPERATOR_PREFS = {
    "language": "zh",
    "theme": "dark",
    "notifications": True,
    "default_kb": None,
    "default_kb_name": None,
}


class SettingsService:
    @staticmethod
    def get_settings(db: Session, user: User) -> Dict:
        can_manage = AuthService.check_permission(db, str(user.id), "model", "manage")
        operator = db.query(OperatorPreference).filter(OperatorPreference.user_id == str(user.id)).first()
        operator_payload = operator.payload if operator else DEFAULT_OPERATOR_PREFS

        admin_payload = None
        if can_manage:
            row = db.query(AdminSettings).filter(AdminSettings.scope == "global").first()
            if row:
                admin_payload = row.payload
            else:
                admin_payload = {
                    "models": [],
                    "skills": [DISTILL_SKILL],
                    "mcp": [],
                    "plugins": [],
                    "security": {"tokenQuotas": True, "approvals": True},
                    "kb": {"allowedUploadTypes": ["pdf", "doc", "docx", "txt", "md", "html", "csv", "json"]},
                }

        return {
            "operator": operator_payload,
            "admin": admin_payload,
            "permissions": {
                "canManageAdmin": can_manage,
            },
        }

    @staticmethod
    @staticmethod
    def get_admin_settings(db: Session):
        """Return the global admin settings payload, or None if not present."""
        row = db.query(AdminSettings).filter(AdminSettings.scope == "global").first()
        if row:
            return row.payload
        return None

    def upsert_operator_preferences(db: Session, user: User, payload: Dict) -> Dict:
        # Merge with existing preferences so partial updates do not blank out fields
        row = db.query(OperatorPreference).filter(OperatorPreference.user_id == str(user.id)).first()
        existing = dict(row.payload) if row else dict(DEFAULT_OPERATOR_PREFS)
        for k, v in payload.items():
            if v is not None:
                existing[k] = v
        if row:
            row.payload = existing
        else:
            db.add(OperatorPreference(id=str(uuid.uuid4()), user_id=str(user.id), payload=existing))
        db.commit()
        return existing

    @staticmethod
    def upsert_admin_settings(db: Session, scope: str, payload: Dict) -> Dict:
        row = db.query(AdminSettings).filter(AdminSettings.scope == scope).first()
        if row:
            row.payload = payload
        else:
            db.add(AdminSettings(id=str(uuid.uuid4()), scope=scope, payload=payload))
        db.commit()
        return payload
