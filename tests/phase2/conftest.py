"""Phase 2 fixtures. Run from the repo root; most tests call Gemini and LangSmith for real.

Run `python rag/ingest.py` first, or let the `ingested` fixture do it when the collection is empty.
"""
import os
import time
from datetime import datetime, timedelta, timezone

import pytest

from rag.config import LANGSMITH_PROJECT, google_api_key

_PLACEHOLDER_PREFIXES = ("your-", "replace-")


def _real(value: str | None) -> bool:
    return bool(value) and not value.startswith(_PLACEHOLDER_PREFIXES)


requires_gemini = pytest.mark.skipif(not _real(google_api_key()), reason="GOOGLE_API_KEY is not set")
requires_langsmith = pytest.mark.skipif(
    not _real(os.getenv("LANGCHAIN_API_KEY")), reason="LANGCHAIN_API_KEY is not set"
)


@pytest.fixture(autouse=True, scope="package")
def _phase2_env():
    """Route traces to the Phase 2 LangSmith project even if .env has moved on to a later phase."""
    previous = {k: os.environ.get(k) for k in ("LANGCHAIN_PROJECT", "LANGCHAIN_TRACING_V2", "PHASE")}
    tracing = "true" if _real(os.getenv("LANGCHAIN_API_KEY")) else "false"
    os.environ.update({"LANGCHAIN_PROJECT": LANGSMITH_PROJECT, "LANGCHAIN_TRACING_V2": tracing, "PHASE": "2"})
    yield
    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


@pytest.fixture(scope="package")
def ingested():
    """Make sure the Chroma collection holds the manual; ingest once if it is empty."""
    from rag.ingest import ingest_manual
    from rag.store import get_vectorstore

    if not get_vectorstore().get(include=[], limit=1)["ids"]:
        ingest_manual()
    return True


@pytest.fixture(scope="package")
def rag_chain(ingested):
    from rag.rag_chain import build_rag_chain

    return build_rag_chain()


@pytest.fixture(scope="package")
def chain(rag_chain):
    return rag_chain[0]


@pytest.fixture(scope="package")
def retriever(rag_chain):
    return rag_chain[1]


def wait_for_runs(predicate, timeout: float = 45.0, **list_kwargs) -> list:
    """Poll LangSmith until `predicate(runs)` holds; traces are uploaded in the background."""
    from langsmith import Client

    client = Client(api_key=os.getenv("LANGCHAIN_API_KEY"))
    deadline = time.monotonic() + timeout
    runs: list = []
    while time.monotonic() < deadline:
        runs = list(client.list_runs(project_name=LANGSMITH_PROJECT, **list_kwargs))
        if predicate(runs):
            return runs
        time.sleep(3)
    return runs


def recent(seconds: int = 5) -> datetime:
    return datetime.now(timezone.utc) - timedelta(seconds=seconds)
