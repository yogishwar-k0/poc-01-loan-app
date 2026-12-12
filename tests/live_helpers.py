"""Helpers for tests that call live services (Gemini, LangSmith). Shared by Phases 3-5."""
import os
import time
from datetime import datetime, timedelta, timezone

import pytest

_PLACEHOLDER_PREFIXES = ("your-", "replace-")


def _real(value: str | None) -> bool:
    return bool(value) and not value.startswith(_PLACEHOLDER_PREFIXES)


def _load_env() -> None:
    import agent  # noqa: F401  (puts the Phase 1 backend on sys.path)
    from app.config import load_environment

    load_environment()


_load_env()

requires_gemini = pytest.mark.skipif(not _real(os.getenv("GOOGLE_API_KEY")), reason="GOOGLE_API_KEY is not set")
requires_langsmith = pytest.mark.skipif(
    not _real(os.getenv("LANGCHAIN_API_KEY")), reason="LANGCHAIN_API_KEY is not set"
)


def phase_env(project: str, phase: int):
    """Generator for a package fixture that routes traces to `project` and logs to `phase`, then restores."""
    previous = {k: os.environ.get(k) for k in ("LANGCHAIN_PROJECT", "LANGCHAIN_TRACING_V2", "PHASE")}
    tracing = "true" if _real(os.getenv("LANGCHAIN_API_KEY")) else "false"
    os.environ.update({"LANGCHAIN_PROJECT": project, "LANGCHAIN_TRACING_V2": tracing, "PHASE": str(phase)})
    yield
    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


def wait_for_runs(project: str, predicate, timeout: float = 45.0, **list_kwargs) -> list:
    """Poll LangSmith until `predicate(runs)` holds; traces are uploaded in the background."""
    from langsmith import Client

    client = Client(api_key=os.getenv("LANGCHAIN_API_KEY"))
    deadline = time.monotonic() + timeout
    runs: list = []
    while time.monotonic() < deadline:
        runs = list(client.list_runs(project_name=project, **list_kwargs))
        if predicate(runs):
            return runs
        time.sleep(3)
    return runs


def recent(seconds: int = 5) -> datetime:
    return datetime.now(timezone.utc) - timedelta(seconds=seconds)
