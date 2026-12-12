"""Phase 2 settings. Every value is read from the environment at call time."""
import os
import threading

from rag import ROOT  # noqa: F401  (also puts the Phase 1 backend on sys.path)
from app.config import load_environment, resolve_repo_path

load_environment()  # .env.local (private) then .env (shared); real environment variables win
# Chroma reads this when it builds a client; keep usage pings off corporate networks.
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

COLLECTION_NAME = "poc_01_loan_manual"
LANGSMITH_PROJECT = "AI-Readiness-POC-01-P2"
NO_ANSWER = "I don't have information about that in the user manual. Please contact our helpdesk."


def chat_model() -> str:
    # The spec's gemini-2.0-flash has been retired by Google; see AGENTS.md section 11.
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def embedding_model() -> str:
    # The spec's text-embedding-004 has been retired by Google; see AGENTS.md section 11.
    return os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-001")


def google_api_key() -> str | None:
    return os.getenv("GOOGLE_API_KEY")


def chroma_dir() -> str:
    return resolve_repo_path(os.getenv("CHROMA_PERSIST_DIR") or "./chroma_db")


def top_k() -> int:
    return int(os.getenv("TOP_K_RESULTS", "4"))


def chunk_size() -> int:
    return int(os.getenv("CHUNK_SIZE", "512"))


def chunk_overlap() -> int:
    return int(os.getenv("CHUNK_OVERLAP", "50"))


_limiters: dict = {}
_limiters_lock = threading.Lock()


def chat_rate_limiter():
    """One client-side limiter shared by every Gemini chat call in the process (None = disabled).

    The free tier allows 15 generate requests per minute per model, and a ReAct turn makes several, so
    calls wait their turn here instead of failing with 429. Set GEMINI_REQUESTS_PER_MINUTE to your plan's
    limit (0 disables the limiter).
    """
    from langchain_core.rate_limiters import InMemoryRateLimiter

    per_minute = float(os.getenv("GEMINI_REQUESTS_PER_MINUTE", "12"))
    if per_minute <= 0:
        return None
    with _limiters_lock:  # two threads racing on first use must share one limiter, or the rate doubles
        if per_minute not in _limiters:
            _limiters[per_minute] = InMemoryRateLimiter(
                requests_per_second=per_minute / 60, check_every_n_seconds=0.1, max_bucket_size=3,
            )
        return _limiters[per_minute]


def short_model_name(name: str) -> str:
    return name.removeprefix("models/")
