"""Shared fixtures across all phase test suites (run from the repo root)."""
import pytest

from app.utils.logging_config import configure_logging
from app.utils.otel_config import setup_tracing


@pytest.fixture(autouse=True, scope="session")
def _observability():
    """Install structlog + the capsys-safe OTel provider once per test session.

    Both write through a proxy that resolves sys.stdout at emit time, so `capsys`
    captures spans and JSON logs even though setup happens before capture starts.
    """
    configure_logging()
    setup_tracing()
    yield
