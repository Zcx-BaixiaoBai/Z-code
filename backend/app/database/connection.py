# -*- coding: utf-8 -*-
"""Database connection management."""
import os
import uuid
import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Best-effort load of .env so DEFAULT_ADMIN_* and SECRET_KEY are picked up
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

logger = logging.getLogger(__name__)

# SQLite for test/dev, PostgreSQL for production deployments.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./zcode_enterprise.db")

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=10, max_overflow=20)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Yield a transactional database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create registered ORM tables if they do not exist."""
    from app.models.user import User, Identity, Permission
    from app.models.knowledge_base import KnowledgeBase, Document, DocumentChunk, DocumentRelation
    from app.models.qa_history import QAHistory
    from app.models.workspace import WorkspaceGoal, WorkspacePlan, WorkspaceSession
    from app.models.settings import AdminSettings, OperatorPreference
    from app.models.model_gateway import GatewayKeyword, GatewayDetection
    from app.models.work_history import WorkHistoryItem

    Base.metadata.create_all(bind=engine)


def seed_default_admin():
    """Ensure a default admin identity/user exists for new environments.

    Reads DEFAULT_ADMIN_USERNAME / DEFAULT_ADMIN_PASSWORD / DEFAULT_ADMIN_EMAIL
    from the environment. Re-asserts the configured password on every startup so
    a rotation is applied without a manual database change.
    """
    import os as _os
    from app.services.auth_service import AuthService

    admin_username = (_os.getenv("DEFAULT_ADMIN_USERNAME") or "").strip()
    admin_password = _os.getenv("DEFAULT_ADMIN_PASSWORD") or ""
    admin_email = (_os.getenv("DEFAULT_ADMIN_EMAIL") or "").strip() or None

    if not admin_username:
        return

    try:
        from app.models.user import User, Identity, Permission
    except Exception:
        return

    db = SessionLocal()
    try:
        admin_user = db.query(User).filter(User.username == admin_username).first()
        if not admin_user:
            if not admin_password or len(admin_password) < 8:
                logger.warning("DEFAULT_ADMIN_PASSWORD missing or weak; admin user not created")
                return
            admin_user = User(
                id=str(__import__("uuid").uuid4()),
                username=admin_username,
                password_hash=AuthService.get_password_hash(admin_password),
                display_name="Administrator",
                email=admin_email,
                is_active=True,
            )
            db.add(admin_user)
            db.flush()
        elif admin_password and len(admin_password) >= 8:
            admin_user.password_hash = AuthService.get_password_hash(admin_password)
            if admin_email:
                admin_user.email = admin_email

        identity = db.query(Identity).filter(Identity.name == "admin").first()
        if not identity:
            identity = Identity(id=str(uuid.uuid4()), name="admin", description="Default admin identity")
            db.add(identity)
            db.flush()

        default_permissions = [
            ("user", ["read", "write", "manage"]),
            ("identity", ["read", "write", "manage"]),
            ("kb", ["read", "write", "manage"]),
            ("skill", ["read", "write", "manage"]),
            ("mcp", ["read", "write", "manage"]),
            ("plugin", ["read", "write", "manage"]),
            ("model", ["read", "write", "manage"]),
            ("token", ["read", "write", "manage"]),
        ]
        existing_types = {
            p.resource_type
            for p in db.query(Permission).filter(Permission.identity_id == identity.id).all()
        }
        for resource_type, actions in default_permissions:
            if resource_type in existing_types:
                continue
            db.add(
                Permission(
                    id=str(uuid.uuid4()),
                    identity_id=identity.id,
                    resource_type=resource_type,
                    resource_id=None,
                    actions=actions,
                )
            )

        admin_user.identity_id = identity.id
        db.commit()
    except Exception:
        logger.exception("Failed to seed default admin identity")
        db.rollback()
    finally:
        db.close()
    


