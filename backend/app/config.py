"""Dynamic environment helpers — every value is resolved at call time, never at import."""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

# backend/app/config.py -> parents: app, backend, <repo root>
REPO_ROOT = Path(__file__).resolve().parents[2]
_DEV_SECRET_KEY = "dev-insecure-secret-key-change-me"
_warned_default_secret = False


def load_environment() -> None:
    """Load `.env.local` (private, gitignored) then `.env` (shared, committed).

    Real environment variables win over both, and `.env.local` wins over `.env` (python-dotenv never overrides a
    value that is already set, so the first file loaded takes precedence). Safe to call repeatedly.
    """
    load_dotenv(REPO_ROOT / ".env.local")
    load_dotenv(REPO_ROOT / ".env")


load_environment()


def resolve_repo_path(value: str) -> str:
    """Make a relative path absolute against the repo root, so it never depends on the working directory."""
    path = Path(value)
    return str(path if path.is_absolute() else REPO_ROOT / path)


def get_database_url() -> str:
    url = os.getenv("DATABASE_URL") or "sqlite:///./loan_app.db"
    prefix = "sqlite:///"
    if url.startswith(prefix):
        target = url[len(prefix):]
        # `sqlite:////abs/path` and `sqlite:///C:/abs/path` are absolute, `:memory:` has no file
        if target and target != ":memory:" and not target.startswith("/") and not Path(target).is_absolute():
            return prefix + (REPO_ROOT / target).as_posix()
    return url


def get_secret_key() -> str:
    global _warned_default_secret
    # `or`, not a getenv default: an empty `SECRET_KEY=` (the .env.local template) must not become an empty key
    key = os.getenv("SECRET_KEY") or _DEV_SECRET_KEY
    if key == _DEV_SECRET_KEY and not _warned_default_secret:
        _warned_default_secret = True
        logging.getLogger("app.config").warning(
            "SECRET_KEY is not set: using the public dev-only default, so anyone can forge login tokens. "
            "Set SECRET_KEY in .env.local (python -c \"import secrets; print(secrets.token_hex(32))\")."
        )
    return key


def get_jwt_algorithm() -> str:
    return "HS256"


def get_access_token_expire_hours() -> int:
    return int(os.getenv("ACCESS_TOKEN_EXPIRE_HOURS", "24"))


def get_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:8501")
    return [o.strip() for o in raw.split(",") if o.strip()]


def get_poc_id() -> str:
    return os.getenv("POC_ID", "POC-01")


def get_phase() -> int:
    try:
        return int(os.getenv("PHASE", "1"))
    except ValueError:
        return 1


def get_associate_id() -> str:
    return os.getenv("ASSOCIATE_ID", "unknown")


def get_log_level() -> str:
    return os.getenv("LOG_LEVEL", "INFO").upper()


def get_otel_service_name() -> str:
    return os.getenv("OTEL_SERVICE_NAME", "poc-01-loan-app")


def otel_console_export_enabled() -> bool:
    return os.getenv("OTEL_CONSOLE_EXPORT", "true").lower() == "true"
