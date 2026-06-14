# -*- coding: utf-8 -*-
"""Authentication and permission service."""
from __future__ import annotations

import os
import uuid
import hashlib
import hmac
import base64
from datetime import datetime, timedelta
from typing import Optional, List

from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.models.user import User, Identity, Permission


def _hash_password(password: str) -> str:
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 100000)
    return base64.b64encode(salt + key).decode()


def _verify_password(password: str, hashed: str) -> bool:
    try:
        decoded = base64.b64decode(hashed)
        salt, stored_key = decoded[:16], decoded[16:]
        new_key = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 100000)
        return hmac.compare_digest(stored_key, new_key)
    except Exception:
        return False


SECRET_KEY = (
    os.getenv("SECRET_KEY")
    or os.getenv("AUTH_SECRET_KEY")
    or "your-secret-key-change-in-production"
)
if SECRET_KEY == "your-secret-key-change-in-production":
    import logging as _logging
    _logging.getLogger(__name__).warning(
        "Using default SECRET_KEY. Set SECRET_KEY (or AUTH_SECRET_KEY) in the environment before production."
    )
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 480


class AuthService:
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        return _verify_password(plain_password, hashed_password)

    @staticmethod
    def get_password_hash(password: str) -> str:
        return _hash_password(password)

    @staticmethod
    def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
        to_encode = data.copy()
        expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
        to_encode.update({"exp": expire})
        return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

    @staticmethod
    def decode_token(token: str) -> Optional[dict]:
        try:
            return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            return None

    @staticmethod
    def authenticate_user(db: Session, username: str, password: str) -> Optional[User]:
        user = db.query(User).filter(User.username == username).first()
        if not user or not AuthService.verify_password(password, user.password_hash):
            return None
        return user

    @staticmethod
    def create_user(db: Session, username: str, password: str,
                    display_name: str = None, email: str = None,
                    identity_id: str = None) -> User:
        user = User(
            id=str(uuid.uuid4()),
            username=username,
            password_hash=AuthService.get_password_hash(password),
            display_name=display_name or username,
            email=email,
            identity_id=str(identity_id) if identity_id else None,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def create_identity(db: Session, name: str, description: str = None) -> Identity:
        identity = Identity(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
        )
        db.add(identity)
        db.commit()
        db.refresh(identity)
        return identity

    @staticmethod
    def set_permission(db: Session, identity_id: str, resource_type: str,
                       actions: List[str], resource_id: str = None) -> Permission:
        permission = db.query(Permission).filter(
            Permission.identity_id == str(identity_id),
            Permission.resource_type == resource_type,
            Permission.resource_id == (str(resource_id) if resource_id else None),
        ).first()

        if permission:
            permission.actions = actions
        else:
            permission = Permission(
                id=str(uuid.uuid4()),
                identity_id=str(identity_id),
                resource_type=resource_type,
                resource_id=str(resource_id) if resource_id else None,
                actions=actions,
            )
            db.add(permission)

        db.commit()
        db.refresh(permission)
        return permission

    @staticmethod
    def check_permission(db: Session, user_id: str, resource_type: str,
                         action: str, resource_id: str = None) -> bool:
        user = db.query(User).filter(User.id == str(user_id)).first()
        if not user or not user.identity_id:
            return False

        query = db.query(Permission).filter(
            Permission.identity_id == str(user.identity_id),
            Permission.resource_type == resource_type,
        )
        if resource_id:
            query = query.filter(
                (Permission.resource_id == str(resource_id)) | (Permission.resource_id.is_(None))
            )
        else:
            query = query.filter(Permission.resource_id.is_(None))

        return any(action in p.actions for p in query.all())

    @staticmethod
    def get_user_by_username(db: Session, username: str) -> Optional[User]:
        return db.query(User).filter(User.username == username).first()

    @staticmethod
    def get_identity_permissions(db: Session, identity_id: str) -> List[Permission]:
        return db.query(Permission).filter(Permission.identity_id == str(identity_id)).all()

    @staticmethod
    def get_identity_users(db: Session, identity_id: str) -> List[User]:
        return db.query(User).filter(User.identity_id == str(identity_id)).all()
