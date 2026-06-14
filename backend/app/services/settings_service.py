# -*- coding: utf-8 -*-
"""Settings service for admin-facing tunability and clean operator UX."""
from __future__ import annotations

import uuid
from typing import Dict
from sqlalchemy.orm import Session

from app.models.settings import AdminSettings, OperatorPreference
from app.models.user import User
from app.services.auth_service import AuthService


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
                    "skills": [],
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
