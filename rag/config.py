"""Phase 2 settings. Every value is read from the environment at call time."""
import os

from dotenv import load_dotenv

from rag import ROOT

load_dotenv(ROOT / ".env")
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
    return os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")


def top_k() -> int:
    return int(os.getenv("TOP_K_RESULTS", "4"))


def chunk_size() -> int:
    return int(os.getenv("CHUNK_SIZE", "512"))


def chunk_overlap() -> int:
    return int(os.getenv("CHUNK_OVERLAP", "50"))


def short_model_name(name: str) -> str:
    return name.removeprefix("models/")
