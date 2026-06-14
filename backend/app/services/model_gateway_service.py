# -*- coding: utf-8 -*-
"""Model gateway service.

All model-calling code paths must funnel through `inspect()` before they
talk to a downstream LLM. The service:

1. Loads active keyword rules from the DB (cached briefly to avoid hitting
   SQLite on every call).
2. For each enabled keyword:
   a. Walks the prompt and looks for `patterns` (substring or `re:...`).
      A hit here is recorded as `detection_type=exact`.
   b. If `semantic=True`, expands the window around each exact hit and
      checks for contextually related tokens. Hits here are recorded as
      `detection_type=semantic`.
3. If ANY detection (exact or semantic) was found on a keyword whose
   `intercept=True`, the gateway returns `should_block=True` along with
   a structured `block_reason`. Otherwise detections are still recorded
   as pass-through audits.

The detection log feeds the per-keyword stats endpoint:

    detection_count       -> total detections (exact + semantic)
    semantic_count        -> detections of type=semantic
    interception_count    -> detections where intercepted=1
    interception_rate     -> interception_count / detection_count
"""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.model_gateway import GatewayKeyword, GatewayDetection


_RULE_CACHE: Dict[str, Tuple[float, List[GatewayKeyword]]] = {}
_CACHE_TTL = 5.0  # seconds
_CACHE_LOCK = threading.Lock()


def _invalidate_cache() -> None:
    with _CACHE_LOCK:
        _RULE_CACHE.clear()


@dataclass
class Detection:
    keyword_id: str
    keyword_name: str
    detection_type: str  # "exact" | "semantic"
    intercepted: bool
    matched_text: str
    context_excerpt: str
    confidence: float
    action: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "keyword_id": self.keyword_id,
            "keyword_name": self.keyword_name,
            "detection_type": self.detection_type,
            "intercepted": self.intercepted,
            "matched_text": self.matched_text,
            "context_excerpt": self.context_excerpt,
            "confidence": self.confidence,
            "action": self.action,
        }


@dataclass
class InspectionResult:
    allowed: bool
    detections: List[Detection] = field(default_factory=list)
    block_reasons: List[str] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return not self.allowed

    def to_dict(self) -> Dict[str, Any]:
        return {
            "allowed": self.allowed,
            "blocked": self.blocked,
            "detections": [d.to_dict() for d in self.detections],
            "block_reasons": list(self.block_reasons),
        }


# v9-B22: snapshot keyword fields into plain dicts at cache time so that
# accessing them never triggers a DetachedInstanceError after the originating
# session closes (expire_on_commit would otherwise try to lazy-load).
_CACHED_FIELDS = ("id", "name", "patterns", "intercept", "semantic",
                  "context_window", "action")


def _load_rules(db: Session) -> List[Dict[str, Any]]:
    """Return all enabled keywords as plain dicts. A short TTL cache keeps
    the hot path cheap while still letting config changes show up within ~5s.
    Returns dicts (not ORM objects) so attribute access works across sessions.
    """
    cache_key = "_all_"
    now = time.time()
    with _CACHE_LOCK:
        cached = _RULE_CACHE.get(cache_key)
        if cached and now - cached[0] < _CACHE_TTL:
            return list(cached[1])
    rows = db.query(GatewayKeyword).filter(GatewayKeyword.enabled == 1).all()
    snapshots = [{f: getattr(r, f) for f in _CACHED_FIELDS} for r in rows]
    with _CACHE_LOCK:
        _RULE_CACHE[cache_key] = (now, list(snapshots))
    return list(snapshots)


def _matches_pattern(pattern: str, text_lower: str) -> Tuple[bool, str]:
    """Return (matched, matched_substring). Patterns starting with `re:`
    are evaluated as regex; everything else is a case-insensitive substring."""
    if not pattern:
        return False, ""
    if pattern.startswith("re:"):
        try:
            m = re.search(pattern[3:], text_lower, flags=re.IGNORECASE)
        except re.error:
            return False, ""
        if m:
            return True, m.group(0)
        return False, ""
    idx = text_lower.find(pattern.lower())
    if idx < 0:
        return False, ""
    return True, text_lower[idx : idx + len(pattern)]


def _semantic_context(text: str, hit_pos: int, hit_len: int, window: int) -> Tuple[str, str, float]:
    """Pull `window` tokens on each side of an exact hit and check for
    contextually related keywords. The semantic check here is a token-Jaccard
    heuristic: if the surrounding window shares enough non-trivial tokens
    with an internal "context glossary", we call it a semantic hit. The
    glossary is the set of lower-case tokens in the surrounding window that
    also appear elsewhere in the full text — i.e. the keyword is being
    *discussed*, not just spelled out.

    Returns (matched_window_text, context_excerpt, confidence)."""
    if window <= 0:
        return "", "", 0.0
    # tokenize on whitespace + punctuation
    tokens = re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]+", text.lower())
    if not tokens:
        return "", "", 0.0
    # approximate hit position in tokens via character offset
    cum = 0
    token_idx = 0
    for i, t in enumerate(tokens):
        cum_next = cum + len(t)
        if cum_next >= hit_pos:
            token_idx = i
            break
        cum = cum_next + 1  # +1 for the separator we lost
    start = max(0, token_idx - window)
    end = min(len(tokens), token_idx + window + 1)
    window_tokens = tokens[start:end]
    if not window_tokens:
        return "", "", 0.0
    # Vocabulary of the rest of the document
    other = tokens[:start] + tokens[end:]
    other_set = set(other)
    overlap = [t for t in window_tokens if t in other_set and len(t) > 2]
    unique_overlap = set(overlap)
    # Jaccard-like ratio between window and the rest
    union = set(window_tokens) | other_set
    jaccard = (len(unique_overlap) / len(union)) if union else 0.0
    # Confidence is a blend of three signals:
    #  1) token-level Jaccard between window and rest (vocabulary reuse)
    #  2) the keyword itself being repeated in the text (talking-about signal)
    #  3) a small floor so a Jaccard hit alone still scores >= 0.5
    hit_text = text[hit_pos : hit_pos + hit_len].lower() if hit_len > 0 else ""
    keyword_repeats = sum(1 for t in tokens if t == hit_text)
    repeat_boost = min(0.3 * max(keyword_repeats - 1, 0), 0.5)
    if unique_overlap:
        confidence = min(0.5 + jaccard + repeat_boost, 0.99)
    elif repeat_boost > 0:
        # Jaccard empty but the keyword is repeated -> still contextual
        confidence = min(0.4 + repeat_boost, 0.95)
    else:
        confidence = 0.0
    excerpt = " ".join(window_tokens)
    return " ".join(window_tokens), excerpt[:400], round(confidence, 3)


def inspect(
    db: Session,
    text: str,
    *,
    source: str = "unknown",
    user_id: Optional[str] = None,
    extra_context: str = "",
) -> InspectionResult:
    """Run the gateway against `text`. Records detections in the DB and
    returns an InspectionResult describing what (if anything) was matched."""
    text = text or ""
    if not text.strip():
        return InspectionResult(allowed=True)

    full_text = text if not extra_context else f"{text}\n{extra_context}"
    text_lower = full_text.lower()

    rules = _load_rules(db)
    if not rules:
        return InspectionResult(allowed=True)

    detections: List[Detection] = []
    block_reasons: List[str] = []

    for kw in rules:
        patterns = list(kw.get("patterns") or [])
        for pat in patterns:
            matched, snippet = _matches_pattern(pat, text_lower)
            if not matched:
                continue
            # find char offset of the snippet for semantic windowing
            offset = text_lower.find(snippet.lower()) if snippet else -1
            kw_id = str(kw.get("id"))
            kw_name = kw.get("name") or ""
            kw_intercept = bool(kw.get("intercept"))
            kw_action = kw.get("action") or "block"
            kw_semantic = bool(kw.get("semantic"))
            kw_window = int(kw.get("context_window") or 0)
            detections.append(
                Detection(
                    keyword_id=kw_id,
                    keyword_name=kw_name,
                    detection_type="exact",
                    intercepted=kw_intercept,
                    matched_text=(snippet or "")[:200],
                    context_excerpt=full_text[max(0, offset - 80) : offset + len(snippet or "") + 80][:400]
                    if offset >= 0
                    else "",
                    confidence=1.0,
                    action=kw_action,
                )
            )
            if kw_intercept:
                block_reasons.append(f"{kw_name}: matched '{snippet}' (exact)")

            if kw_semantic and offset >= 0:
                _window, excerpt, conf = _semantic_context(full_text, offset, len(snippet or ""), kw_window)
                if conf >= 0.5:
                    detections.append(
                        Detection(
                            keyword_id=kw_id,
                            keyword_name=kw_name,
                            detection_type="semantic",
                            intercepted=kw_intercept,
                            matched_text=(snippet or "")[:200],
                            context_excerpt=excerpt,
                            confidence=conf,
                            action=kw_action,
                        )
                    )
                    if kw_intercept:
                        block_reasons.append(
                            f"{kw_name}: contextual match around '{snippet}' (conf {conf:.2f})"
                        )

    # Persist detections (skip if the call is just a "test" with no real model)
    if detections and source != "settings.test":
        for det in detections:
            row = GatewayDetection(
                keyword_id=det.keyword_id,
                detection_type=det.detection_type,
                intercepted=1 if det.intercepted else 0,
                source=source,
                matched_text=det.matched_text,
                context_excerpt=det.context_excerpt,
                user_id=user_id,
                confidence=det.confidence,
            )
            db.add(row)
        try:
            db.commit()
        except Exception:
            db.rollback()

    allowed = not any(d.intercepted for d in detections)
    return InspectionResult(allowed=allowed, detections=detections, block_reasons=block_reasons)


def stats(db: Session) -> Dict[str, Any]:
    """Compute per-keyword aggregate stats from the detection log."""
    keywords = db.query(GatewayKeyword).order_by(desc(GatewayKeyword.created_at)).all()
    rows = db.query(GatewayDetection).all()
    by_kw: Dict[str, List[GatewayDetection]] = {}
    for r in rows:
        by_kw.setdefault(str(r.keyword_id), []).append(r)

    payload = []
    total_detections = 0
    total_intercepted = 0
    total_semantic = 0
    for kw in keywords:
        bucket = by_kw.get(str(kw.id), [])
        detection_count = len(bucket)
        interception_count = sum(1 for d in bucket if d.intercepted)
        semantic_count = sum(1 for d in bucket if d.detection_type == "semantic")
        exact_count = detection_count - semantic_count
        interception_rate = round(interception_count / detection_count, 4) if detection_count else 0.0
        last_detected = max((d.created_at for d in bucket), default=None)
        payload.append({
            "id": str(kw.id),
            "name": kw.name,
            "description": kw.description,
            "patterns": kw.patterns,
            "intercept": bool(kw.intercept),
            "semantic": bool(kw.semantic),
            "context_window": kw.context_window,
            "enabled": bool(kw.enabled),
            "action": kw.action,
            "detection_count": detection_count,
            "exact_count": exact_count,
            "semantic_count": semantic_count,
            "interception_count": interception_count,
            "interception_rate": interception_rate,
            "last_detected_at": last_detected.isoformat() if last_detected else None,
            "created_at": kw.created_at.isoformat() if kw.created_at else None,
        })
        total_detections += detection_count
        total_intercepted += interception_count
        total_semantic += semantic_count

    return {
        "summary": {
            "keyword_count": len(keywords),
            "total_detections": total_detections,
            "total_intercepted": total_intercepted,
            "total_semantic": total_semantic,
            "overall_interception_rate": round(total_intercepted / total_detections, 4)
            if total_detections
            else 0.0,
        },
        "keywords": payload,
    }


def recent_detections(db: Session, limit: int = 100) -> List[Dict[str, Any]]:
    rows = (
        db.query(GatewayDetection)
        .order_by(desc(GatewayDetection.created_at))
        .limit(limit)
        .all()
    )
    name_lookup = {str(k.id): k.name for k in db.query(GatewayKeyword).all()}
    out = []
    for r in rows:
        out.append({
            "id": str(r.id),
            "keyword_id": str(r.keyword_id),
            "keyword_name": name_lookup.get(str(r.keyword_id), "(deleted)"),
            "detection_type": r.detection_type,
            "intercepted": bool(r.intercepted),
            "source": r.source,
            "matched_text": (r.matched_text or "")[:200],
            "context_excerpt": (r.context_excerpt or "")[:400],
            "user_id": r.user_id,
            "confidence": r.confidence,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        })
    return out


def invalidate_cache() -> None:
    """Public hook for routers after CRUD to keep latency low."""
    _invalidate_cache()


