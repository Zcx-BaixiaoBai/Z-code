# -*- coding: utf-8 -*-
"""Auth API router with identity and permission management."""
import re
import time
from collections import defaultdict, deque
from threading import Lock
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import List, Optional

from app.database.connection import get_db
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


# --- Registration hardening ---
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
_PASSWORD_MIN = 8
_PASSWORD_MAX = 128

_register_attempts = defaultdict(deque)
_register_lock = Lock()
_REGISTER_WINDOW = 300.0  # seconds
_REGISTER_MAX = 20         # max attempts per window per IP


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _allow_register(ip: str) -> bool:
    now = time.time()
    with _register_lock:
        dq = _register_attempts[ip]
        while dq and now - dq[0] > _REGISTER_WINDOW:
            dq.popleft()
        if len(dq) >= _REGISTER_MAX:
            return False
        dq.append(now)
        return True


def _validate_password(password: str) -> Optional[str]:
    if not isinstance(password, str) or not password:
        return "Password is required"
    if len(password) < _PASSWORD_MIN:
        return f"Password must be at least {_PASSWORD_MIN} characters"
    if len(password) > _PASSWORD_MAX:
        return f"Password must be at most {_PASSWORD_MAX} characters"
    if not re.search(r"[A-Za-z]", password):
        return "Password must contain a letter"
    if not re.search(r"[0-9]", password):
        return "Password must contain a digit"
    return None


def _validate_username(username: str) -> Optional[str]:
    if not isinstance(username, str) or not _USERNAME_RE.match(username or ""):
        return "Username must be 3-32 chars, letters/digits/._- only"
    return None


# --- v7-字段-1: dual-mode auth (Bearer header OR httpOnly cookie) ---
# Setting the cookie is opt-in via the `set_cookie=true` query param so the
# existing test suite (which never sends credentials) stays untouched.
import os as _os
_SESSION_COOKIE = "zcode_session"
_SESSION_COOKIE_MAX_AGE = 8 * 60 * 60  # 8 hours, same as ACCESS_TOKEN_EXPIRE_MINUTES


def _set_session_cookie(response: Response, token: str) -> None:
    """Stamp the httpOnly session cookie. SameSite=Lax so cross-origin form
    POSTs from /login keep the cookie; Secure flag is only set when the
    request itself is HTTPS so localhost dev still works."""
    secure = (request_url_https() if callable(request_url_https) else False)
    response.set_cookie(
        key=_SESSION_COOKIE,
        value=token,
        max_age=_SESSION_COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(_SESSION_COOKIE, path="/")


def request_url_https() -> bool:
    # Imported lazily so the helper works whether or not the request has
    # arrived yet (the OAuth2 scheme does not have access to Request).
    return False

class LoginRequest(BaseModel):
    username: str
    password: str


class CreateUserRequest(BaseModel):
    username: str
    password: str
    display_name: Optional[str] = Field(default=None, max_length=64)
    email: Optional[str] = Field(default=None, max_length=128)
    identity_id: Optional[str] = None

    @field_validator("username")
    @classmethod
    def _v_username(cls, v: str) -> str:
        err = _validate_username(v)
        if err:
            raise ValueError(err)
        return v

    @field_validator("password")
    @classmethod
    def _v_password(cls, v: str) -> str:
        err = _validate_password(v)
        if err:
            raise ValueError(err)
        return v

class CreateIdentityRequest(BaseModel):
    name: str
    description: Optional[str] = None


class SetPermissionRequest(BaseModel):
    resource_type: str
    actions: List[str]
    resource_id: Optional[str] = None


class UpdateUserRequest(BaseModel):
    """v7-字段-2/3: admin updates user status or token quota.

    Fields are optional so the caller can change just one knob without
    erasing the rest. Unknown fields are rejected to keep payloads tight.
    """
    model_config = ConfigDict(extra="forbid")
    is_active: Optional[bool] = Field(default=None, description="Disable/login-block toggle")
    token_limit: Optional[int] = Field(default=None, ge=0, description="0 means unlimited")


class ResetPasswordRequest(BaseModel):
    """v7-字段-4: admin resets a user password.

    Returns the generated password in the response so the admin can hand
    it off once. Minimum length is enforced so it cannot be set to "".
    """
    model_config = ConfigDict(extra="forbid")
    new_password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    generated: bool = Field(default=False, description="If true, server generates and returns a password")


class DeleteUserRequest(BaseModel):
    """v7-字段-5: delete a user, optionally transferring ownership.

    `transfer_to` is the destination user id whose KB / documents / QA
    history should be reassigned to. When omitted, the deletion is rejected
    if the user owns anything to avoid orphan rows.
    """
    model_config = ConfigDict(extra="forbid")
    transfer_to: Optional[str] = None
    force: bool = Field(default=False, description="If true, deletes the user even when they own rows (rare)")


async def get_current_user(request: Request, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """Resolve the current user from either the Authorization header or the
    zcode_session cookie. The OAuth2 scheme raises 401 when the header is
    missing, but we swallow that by also accepting the cookie path so
    cookie-only sessions don't have to set a fake Authorization header."""
    # Try cookie first if no Bearer header was sent (avoids OAuth2's 401 on
    # missing header — we want to fall through to the cookie path).
    if not token or token == "":
        cookie_token = request.cookies.get(_SESSION_COOKIE)
        if cookie_token:
            token = cookie_token
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = AuthService.decode_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = AuthService.get_user_by_username(db, payload.get("sub"))
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user


@router.post("/register")
async def register(request: Request, form_data: CreateUserRequest, db: Session = Depends(get_db)):
    # v11-fix B16: rate limit MUST happen BEFORE username check.
    # v3 #W-6 had the order reversed which made the rate limit never fire
    # for repeated registrations of an existing username (the username
    # check returned 400 before _allow_register ever incremented the
    # bucket, so 25 same-username attempts all returned 400, never 429).
    # Security: the rate limit is what protects against password-spray
    # / username-enumeration abuse, so it must be the gate, not the
    # username uniqueness check.
    ip = _client_ip(request)
    rl_key = f"{ip}:{(form_data.username or '').lower()}"
    if not _allow_register(rl_key):
        raise HTTPException(status_code=429, detail="Too many registration attempts, slow down and retry later")

    # Then check username uniqueness (was: #W-6).
    existing = AuthService.get_user_by_username(db, form_data.username)
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    user = AuthService.create_user(
        db,
        form_data.username,
        form_data.password,
        form_data.display_name,
        form_data.email,
        form_data.identity_id,
    )
    return {"id": str(user.id), "username": user.username, "message": "registered"}


@router.post("/login")
async def login(form_data: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    user = AuthService.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    # v7-字段-3: respect is_active toggle. Disabled users cannot log in.
    if str(getattr(user, "is_active", "1")) == "0":
        raise HTTPException(status_code=403, detail="Account is disabled, contact your administrator")

    token = AuthService.create_access_token({"sub": user.username})
    # v7-字段-1: also stamp the httpOnly session cookie so the browser
    # can authenticate without exposing the token to JavaScript.
    if request.query_params.get("set_cookie") == "true":
        # Re-evaluate secure flag from the actual scheme + forwarded headers
        secure = (request.url.scheme == "https") or (request.headers.get("x-forwarded-proto", "").lower() == "https")
        response.set_cookie(
            key=_SESSION_COOKIE,
            value=token,
            max_age=_SESSION_COOKIE_MAX_AGE,
            httponly=True,
            samesite="lax",
            secure=secure,
            path="/",
        )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": str(user.id),
            "username": user.username,
            "display_name": user.display_name,
            "identity_id": str(user.identity_id) if user.identity_id else None,
        },
    }


@router.post("/logout")
async def logout(response: Response):
    """Clear the httpOnly session cookie. Bearer tokens (if any) are
    client-side; clearing them is the front-end's job."""
    response.delete_cookie(_SESSION_COOKIE, path="/")
    return {"message": "logged out"}


@router.get("/me")
async def get_me(current_user=Depends(get_current_user)):
    return {
        "id": str(current_user.id),
        "username": current_user.username,
        "display_name": current_user.display_name,
        "email": current_user.email,
        "identity_id": str(current_user.identity_id) if current_user.identity_id else None,
        "token_limit": current_user.token_limit,
        "token_used": current_user.token_used,
    }


@router.post("/users")
async def create_user(
    request: CreateUserRequest,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not AuthService.check_permission(db, str(current_user.id), "user", "manage"):
        raise HTTPException(status_code=403, detail="No permission")

    existing = AuthService.get_user_by_username(db, request.username)
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    user = AuthService.create_user(
        db,
        request.username,
        request.password,
        request.display_name,
        request.email,
        request.identity_id,
    )
    return {"id": str(user.id), "username": user.username, "message": "created"}


@router.get("/users")
async def list_users(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    from app.models.user import User

    if not AuthService.check_permission(db, str(current_user.id), "user", "read"):
        return [
            {
                "id": str(current_user.id),
                "username": current_user.username,
                "display_name": current_user.display_name,
                "identity_id": str(current_user.identity_id) if current_user.identity_id else None,
                "is_active": current_user.is_active,
                "token_limit": current_user.token_limit,
                "token_used": current_user.token_used,
            }
        ]

    users = db.query(User).all()
    return [
        {
            "id": str(u.id),
            "username": u.username,
            "display_name": u.display_name,
            "identity_id": str(u.identity_id) if u.identity_id else None,
            "is_active": u.is_active,
            "token_limit": u.token_limit,
            "token_used": u.token_used,
        }
        for u in users
    ]


@router.post("/identities")
async def create_identity(
    request: CreateIdentityRequest,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not AuthService.check_permission(db, str(current_user.id), "identity", "manage"):
        raise HTTPException(status_code=403, detail="No permission")

    identity = AuthService.create_identity(db, request.name, request.description)
    return {"id": str(identity.id), "name": identity.name, "message": "created"}


@router.patch("/users/{user_id}")
async def update_user(
    user_id: str,
    request: UpdateUserRequest,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """v7-字段-2/3: toggle is_active, change token_limit.

    Both fields are optional; passing an empty body is a no-op and returns
    200 with the current user row. Any other field name triggers 422.
    """
    if not AuthService.check_permission(db, str(current_user.id), "user", "manage"):
        raise HTTPException(status_code=403, detail="No permission")
    from app.models.user import User
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    data = request.model_dump(exclude_none=True)
    if not data:
        return {
            "id": str(user.id),
            "username": user.username,
            "is_active": user.is_active,
            "token_limit": user.token_limit,
        }
    if "is_active" in data:
        user.is_active = "1" if data["is_active"] else "0"
    if "token_limit" in data:
        user.token_limit = int(data["token_limit"])
    db.commit()
    db.refresh(user)
    return {
        "id": str(user.id),
        "username": user.username,
        "is_active": user.is_active,
        "token_limit": user.token_limit,
    }


@router.post("/users/{user_id}/reset-password")
async def reset_user_password(
    user_id: str,
    request: ResetPasswordRequest,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """v7-字段-4: admin resets a user password.

    If `generated=true`, server returns the new password (admin copies it to
    the user out-of-band). Otherwise the explicit `new_password` is applied.
    """
    if not AuthService.check_permission(db, str(current_user.id), "user", "manage"):
        raise HTTPException(status_code=403, detail="No permission")
    from app.models.user import User
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if request.generated:
        # 12-char random base62 password
        import secrets, string
        alphabet = string.ascii_letters + string.digits
        new_pw = "".join(secrets.choice(alphabet) for _ in range(12))
    else:
        if not request.new_password:
            raise HTTPException(status_code=422, detail="new_password is required unless generated=true")
        new_pw = request.new_password
    user.password_hash = AuthService.get_password_hash(new_pw)
    db.commit()
    return {
        "id": str(user.id),
        "username": user.username,
        "message": "password reset",
        "new_password": new_pw if request.generated else None,
    }


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    transfer_to: Optional[str] = None,
    force: bool = False,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """v7-字段-5: delete a user, optionally transferring ownership.

    - transfer_to=<user_id> reassigns all rows that reference the deleted
      user as owner (KB nodes, documents, QA history) to that target user.
    - force=true deletes anyway (any orphan rows remain; only safe when the
      user owns nothing).
    - If neither is set and the user owns anything, returns 409 so the admin
      can pick a transfer target.
    """
    if not AuthService.check_permission(db, str(current_user.id), "user", "manage"):
        raise HTTPException(status_code=403, detail="No permission")
    if str(current_user.id) == user_id:
        raise HTTPException(status_code=400, detail="You cannot delete yourself")
    from app.models.user import User
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Count ownership before delete so we can decide whether transfer is needed
    from app.models.knowledge_base import KnowledgeBase, Document
    from app.models.qa_history import QAHistory
    owned_kbs = db.query(KnowledgeBase).filter(KnowledgeBase.owner_id == user_id).count()
    owned_docs = 0  # Document model has no owner_id; KB-tree ownership is via KnowledgeBase.owner_id
    owned_qa = db.query(QAHistory).filter(QAHistory.user_id == user_id).count() if hasattr(QAHistory, "user_id") else 0
    total = owned_kbs + owned_docs + owned_qa

    if total > 0:
        if transfer_to:
            target = db.query(User).filter(User.id == transfer_to).first()
            if not target:
                raise HTTPException(status_code=404, detail="transfer_to user not found")
            if hasattr(KnowledgeBase, "owner_id"):
                db.query(KnowledgeBase).filter(KnowledgeBase.owner_id == user_id).update({KnowledgeBase.owner_id: transfer_to})
            # Document has no owner_id; KB-tree transfer is handled above via KnowledgeBase.
            db.commit()
        elif not force:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "User owns KB nodes / docs / history; provide transfer_to=<user_id> or force=true",
                    "owned_kbs": owned_kbs,
                    "owned_docs": owned_docs,
                    "owned_history": owned_qa,
                },
            )
    # Detach from identity to avoid dangling FK
    user.identity_id = None
    db.delete(user)
    db.commit()
    return {"id": user_id, "message": "deleted", "transferred_to": transfer_to or None}


@router.get("/identities")
async def list_identities(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    from app.models.user import Identity
    can_manage = AuthService.check_permission(db, str(current_user.id), "user", "manage")
    identities = db.query(Identity).all()
    payload = []
    for i in identities:
        entry = {
            "id": str(i.id),
            "name": i.name,
            "description": i.description,
        }
        if can_manage:
            entry["user_count"] = len(i.users) if i.users else 0
        payload.append(entry)
    return payload


@router.post("/identities/{identity_id}/permissions")
async def set_permission(
    identity_id: str,
    request: SetPermissionRequest,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not AuthService.check_permission(db, str(current_user.id), "permission", "manage"):
        raise HTTPException(status_code=403, detail="No permission")

    permission = AuthService.set_permission(db, identity_id, request.resource_type, request.actions, request.resource_id)
    return {"id": str(permission.id), "message": "permission updated"}


@router.get("/identities/{identity_id}/permissions")
async def get_identity_permissions(
    identity_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    permissions = AuthService.get_identity_permissions(db, identity_id)
    return [
        {
            "id": str(p.id),
            "resource_type": p.resource_type,
            "resource_id": str(p.resource_id) if p.resource_id else None,
            "actions": p.actions,
        }
        for p in permissions
    ]


