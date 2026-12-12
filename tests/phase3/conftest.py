"""Phase 3 fixtures: a seeded live API (`running_api`), the agent executor and LangSmith routing."""
import pytest

from agent.config import LANGSMITH_PROJECT
from tests.live_helpers import phase_env


@pytest.fixture(autouse=True, scope="package")
def _phase3_env():
    """Route traces to AI-Readiness-POC-01-P3 and tag logs with phase 3, whatever .env says."""
    yield from phase_env(LANGSMITH_PROJECT, 3)


@pytest.fixture(scope="package")
def executor(running_api):
    from agent.agent import build_agent

    return build_agent()


def tools_called(result: dict) -> list[str]:
    return [action.tool for action, _ in result["intermediate_steps"]]
