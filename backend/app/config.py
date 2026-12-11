"""Dynamic environment helpers — every value is resolved at call time, never at import."""
import os

from dotenv import load_dotenv

load_dotenv()


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", "sqlite:///./loan_app.db")


def get_secret_key() -> str:
    return os.getenv("SECRET_KEY", "dev-insecure-secret-key-change-me")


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
