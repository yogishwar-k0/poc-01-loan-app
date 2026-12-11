"""Phase 3 settings. Every value is read from the environment at call time."""
import os

from dotenv import load_dotenv

from agent import ROOT

load_dotenv(ROOT / ".env")

LANGSMITH_PROJECT = "AI-Readiness-POC-01-P3"
SUMMARY_THRESHOLD = 2000


def api_base() -> str:
    return os.getenv("API_BASE_URL", "http://localhost:8000/api/v1").rstrip("/")


def api_token() -> str:
    return os.getenv("API_JWT_TOKEN", "")


def api_timeout() -> float:
    return float(os.getenv("API_TIMEOUT_SECONDS", "10"))


def agent_model() -> str:
    # The spec's gemini-2.0-flash is retired (AGENTS.md section 11); AGENT_MODEL overrides the shared default.
    return os.getenv("AGENT_MODEL") or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def google_api_key() -> str | None:
    return os.getenv("GOOGLE_API_KEY")
