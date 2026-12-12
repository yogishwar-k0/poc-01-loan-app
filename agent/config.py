"""Phase 3 settings. Every value is read from the environment at call time."""
import os

from agent import ROOT  # noqa: F401  (also puts the Phase 1 backend on sys.path)
from app.config import load_environment

load_environment()  # .env.local (private) then .env (shared); real environment variables win

LANGSMITH_PROJECT = "AI-Readiness-POC-01-P3"
SUMMARY_THRESHOLD = 2000


def api_base() -> str:
    return (os.getenv("API_BASE_URL") or "http://127.0.0.1:8000/api/v1").rstrip("/")


def api_token() -> str:
    return os.getenv("API_JWT_TOKEN", "")


def api_timeout() -> float:
    return float(os.getenv("API_TIMEOUT_SECONDS", "10"))


def agent_model() -> str:
    # The spec's gemini-2.0-flash is retired (AGENTS.md section 11); AGENT_MODEL overrides the shared default.
    return os.getenv("AGENT_MODEL") or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def google_api_key() -> str | None:
    return os.getenv("GOOGLE_API_KEY")
