"""Phase 3 end-to-end agent tests: TC-01-P3-E2E-01..06 (live API + real Gemini calls)."""
import re

from agent.agent import run_agent
from agent.config import LANGSMITH_PROJECT
from tests.live_helpers import recent, requires_gemini, requires_langsmith, wait_for_runs
from tests.phase3.conftest import tools_called

pytestmark = requires_gemini

STATUS_WORDS = ("submitted", "under review", "under_review", "approved", "rejected", "disbursed", "not found")


def test_tc_01_p3_e2e_01_status_query(running_api, executor):
    """TC-01-P3-E2E-01: the agent reports the live status of application 1."""
    result = run_agent(f"What is the status of application {running_api['application_id']}?", executor)

    assert "get_application_details" in tools_called(result)
    assert any(word in result["output"].lower() for word in STATUS_WORDS)


def test_tc_01_p3_e2e_02_multi_tool_query(running_api, executor):
    """TC-01-P3-E2E-02: a record + policy question uses both the lookup and the policy tool."""
    result = run_agent(
        f"What is the status of application {running_api['application_id']}, and what documents are "
        "required for a home loan?",
        executor,
    )

    used = tools_called(result)
    assert "get_application_details" in used
    assert "search_loan_policy" in used


def test_tc_01_p3_e2e_03_policy_only_query(running_api, executor):
    """TC-01-P3-E2E-03: a pure policy question goes to the policy tool and mentions income."""
    result = run_agent("What is the minimum income required for a home loan?", executor)

    assert "search_loan_policy" in tools_called(result)
    output = result["output"].lower()
    assert any(term in output for term in ("income", "monthly", "annual", "40,000"))


def test_tc_01_p3_e2e_04_count_query(running_api, executor):
    """TC-01-P3-E2E-04: 'pending review' is answered with a count from live data.

    The seed has exactly one application under review (and one submitted), so the count must be 1.
    """
    result = run_agent("How many applications are currently pending review?", executor)

    output = result["output"].lower()
    assert re.search(r"\b(1|one)\b", output), output
    assert set(tools_called(result)) & {"list_applications", "get_dashboard_summary"}


def test_tc_01_p3_e2e_05_ambiguous_query(running_api, executor):
    """TC-01-P3-E2E-05: a vague question still gets a coherent answer."""
    result = run_agent("Tell me about loans", executor)

    assert isinstance(result["output"], str)
    assert len(result["output"]) > 10
    assert "agent stopped" not in result["output"].lower()


@requires_langsmith
def test_tc_01_p3_e2e_06_langsmith_trace(running_api, executor):
    """TC-01-P3-E2E-06: agent runs are recorded in AI-Readiness-POC-01-P3."""
    since = recent()
    run_agent("Give me the dashboard summary.", executor)

    runs = wait_for_runs(LANGSMITH_PROJECT, lambda rs: any(r.name == "loan_agent_query" for r in rs),
                         start_time=since, is_root=True)
    assert any(r.name == "loan_agent_query" for r in runs), "No LangSmith trace found for loan_agent_query"
