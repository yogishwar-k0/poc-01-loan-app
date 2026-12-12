"""Phase 4 fixtures: its own seeded API (these tests write data), the chat executor and LangSmith routing."""
import pytest

from mcp_server.config import LANGSMITH_PROJECT
from tests.conftest import serve_seeded_api
from tests.live_helpers import phase_env


@pytest.fixture(autouse=True, scope="session")
def _phase4_env():
    """Route traces to AI-Readiness-POC-01-P4 and tag logs with phase 4, whatever .env says."""
    yield from phase_env(LANGSMITH_PROJECT, 4)


@pytest.fixture(scope="session")
def running_api(tmp_path_factory):
    """A separate seeded API for Phase 4: submit/update/upload tests mutate it, so Phase 3's exact-count
    assertions never see those changes."""
    yield from serve_seeded_api(tmp_path_factory)


@pytest.fixture(scope="session")
def executor(running_api):
    from mcp_server.chat_interface import build_executor

    return build_executor()


def tools_called(result: dict) -> list[str]:
    return [action.tool for action, _ in result["intermediate_steps"]]
