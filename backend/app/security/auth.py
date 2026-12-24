import secrets
from datetime import timedelta

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AdminSession, AdminUser, AuditLog
from ..timeutils import ensure_utc, utcnow
from .passwords import hash_password, token_digest, verify_password

ROLE_ORDER = {"viewer": 1, "analyst": 2, "researcher": 3, "admin": 4}


def ensure_initial_admin(db: Session, email: str, password: str) -> None:
    existing = db.query(AdminUser).filter(AdminUser.email == email.lower()).one_or_none()
    if existing is None:
        db.add(AdminUser(email=email.lower(), password_hash=hash_password(password), role="admin"))
        db.flush()


def authenticate(db: Session, email: str, password: str) -> AdminUser | None:
    user = db.query(AdminUser).filter(AdminUser.email == email.lower()).one_or_none()
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        return None
    return user


def create_admin_session(db: Session, user: AdminUser) -> tuple[str, str, AdminSession]:
    token = secrets.token_urlsafe(48)
    csrf = secrets.token_urlsafe(32)
    row = AdminSession(
        user_id=user.id,
        token_hash=token_digest(token),
        csrf_token=csrf,
        expires_at=utcnow() + timedelta(hours=12),
    )
    db.add(row)
    db.flush()
    return token, csrf, row


def audit(db: Session, actor: AdminUser | None, action: str, target: str = "", detail: dict | None = None) -> None:
    db.add(
        AuditLog(
            actor_user_id=actor.id if actor else None,
            actor_email=actor.email if actor else "anonymous",
            action=action,
            target=target,
            detail=detail or {},
        )
    )


def get_current_admin(request: Request, db: Session = Depends(get_db)) -> AdminUser:
    token = request.cookies.get("admin_session")
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "administrative authentication required")
    row = db.query(AdminSession).filter(AdminSession.token_hash == token_digest(token)).one_or_none()
    if row is None or row.revoked_at is not None or ensure_utc(row.expires_at) <= utcnow():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "administrative session expired")
    user = db.get(AdminUser, row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "administrative user unavailable")
    request.state.admin_session_row = row
    return user


def require_role(minimum_role: str):
    def dependency(user: AdminUser = Depends(get_current_admin)) -> AdminUser:
        if ROLE_ORDER.get(user.role, 0) < ROLE_ORDER.get(minimum_role, 99):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient administrative role")
        return user

    return dependency


def require_csrf(request: Request, user: AdminUser = Depends(get_current_admin)) -> AdminUser:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        row = getattr(request.state, "admin_session_row", None)
        supplied = request.headers.get("x-csrf-token", "")
        if row is None or not supplied or not secrets.compare_digest(supplied, row.csrf_token):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "valid CSRF token required")
    return user


def privileged_user(minimum_role: str):
    def dependency(request: Request, user: AdminUser = Depends(require_role(minimum_role))) -> AdminUser:
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            row = getattr(request.state, "admin_session_row", None)
            supplied = request.headers.get("x-csrf-token", "")
            if row is None or not supplied or not secrets.compare_digest(supplied, row.csrf_token):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "valid CSRF token required")
        return user

    return dependency


def revoke_admin_session(db: Session, token: str) -> None:
    row = db.query(AdminSession).filter(AdminSession.token_hash == token_digest(token)).one_or_none()
    if row and row.revoked_at is None:
        row.revoked_at = utcnow()
        db.flush()
