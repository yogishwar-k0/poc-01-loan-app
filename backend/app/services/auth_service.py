"""User registration, login and password hashing (bcrypt directly — no passlib)."""
from functools import lru_cache

import bcrypt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.schemas.auth import UserLoginSchema, UserRegisterSchema
from app.services.exceptions import AuthenticationError, ConflictError
from app.utils.otel_config import db_span


def _password_bytes(password: str) -> bytes:
    # bcrypt only uses the first 72 bytes and bcrypt>=5 rejects longer input.
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    if len(password.encode("utf-8")) > 72:
        return False  # registration rejects these, so a longer attempt must not match a truncated hash
    try:
        return bcrypt.checkpw(_password_bytes(password), hashed_password.encode("utf-8"))
    except ValueError:
        return False


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password("not-a-real-password")


def get_user_by_email(db: Session, email: str) -> User | None:
    with db_span("select", "users"):
        return db.scalar(select(User).where(User.email == email.lower()))


def register_user(db: Session, data: UserRegisterSchema) -> User:
    email = data.email.lower()
    if get_user_by_email(db, email) is not None:
        raise ConflictError(f"A user with email '{email}' already exists")
    user = User(
        name=data.name,
        email=email,
        hashed_password=hash_password(data.password),
        role=data.role or UserRole.loan_officer,
    )
    with db_span("insert", "users"):
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise ConflictError(f"A user with email '{email}' already exists")
        db.refresh(user)
    return user


def authenticate_user(db: Session, data: UserLoginSchema) -> User:
    user = get_user_by_email(db, data.email)
    # Always run one bcrypt check, so an unknown email takes as long as a wrong password (no account enumeration).
    password_ok = verify_password(data.password, user.hashed_password if user else _dummy_hash())
    if user is None or not password_ok:
        raise AuthenticationError("Invalid email or password")
    return user
