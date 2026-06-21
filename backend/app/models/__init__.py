# -*- coding: utf-8 -*-
"""Database model package."""
from app.models.user import User, Identity, Permission
from app.models.knowledge_base import KnowledgeBase, Document, DocumentChunk, DocumentRelation
from app.models.qa_history import QAHistory
from app.models.workspace import WorkspaceGoal, WorkspacePlan, WorkspaceSession
from app.models.settings import AdminSettings, OperatorPreference

__all__ = [
    "User", "Identity", "Permission",
    "KnowledgeBase", "Document", "DocumentChunk", "DocumentRelation",
    "QAHistory",
    "WorkspaceGoal", "WorkspacePlan", "WorkspaceSession",
    "AdminSettings", "OperatorPreference",
]

from app.models.model_gateway import GatewayKeyword, GatewayDetection
from app.models.work_history import WorkHistoryItem
__all__ += ["GatewayKeyword", "GatewayDetection", "WorkHistoryItem"]


# I2: work sessions (per-user labelled thread anchored on the sidebar)
from app.models.work_session import WorkSession  # noqa: F401
