"""JWT encode/decode, current-user dependency and role-based access control."""
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import get_access_token_expire_hours, get_jwt_algorithm, get_secret_key
from app.database import get_db
from app.models.user import User, UserRole
from app.utils.logging_config import get_logger
from app.utils.otel_config import get_tracer

# auto_error=False so a missing Authorization header yields 401 (not FastAPI's default 403).
_bearer = HTTPBearer(auto_error=False)
logger = get_logger(__name__)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


def create_access_token(user: User) -> tuple[str, int]:
    """Return (token, expires_in_seconds)."""
    expires_delta = timedelta(hours=get_access_token_expire_hours())
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role.value if isinstance(user.role, UserRole) else str(user.role),
        "exp": datetime.now(timezone.utc) + expires_delta,
    }
    token = jwt.encode(payload, get_secret_key(), algorithm=get_jwt_algorithm())
    return token, int(expires_delta.total_seconds())


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, get_secret_key(), algorithms=[get_jwt_algorithm()])


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    with get_tracer("app.auth").start_as_current_span("auth.validate") as span:
        if credentials is None or not credentials.credentials:
            span.set_attribute("auth.token_valid", False)
            logger.warning("auth_failed", operation="auth_validate", status="error", error="missing credentials")
            raise _unauthorized()
        try:
            payload = decode_access_token(credentials.credentials)
            user_id = int(payload.get("sub"))
        except (JWTError, TypeError, ValueError):
            span.set_attribute("auth.token_valid", False)
            logger.warning("auth_failed", operation="auth_validate", status="error", error="invalid token")
            raise _unauthorized()

        user = db.get(User, user_id)
        if user is None:
            span.set_attribute("auth.token_valid", False)
            logger.warning("auth_failed", operation="auth_validate", status="error", error="unknown user")
            raise _unauthorized()

        span.set_attribute("auth.token_valid", True)
        span.set_attribute("auth.user_id", user.id)
        span.set_attribute("auth.user_email", user.email)
        return user


def require_roles(*roles: UserRole):
    """Dependency factory: allow only users holding one of `roles`."""

    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role.value}' is not permitted to perform this action",
            )
        return user

    return _checker
