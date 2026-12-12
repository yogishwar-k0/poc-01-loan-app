"""Phase 5 end-to-end tests: TC-01-P5-E2E-01..07 (live API + real Gemini calls)."""
import pytest

from multi_agent.config import LANGSMITH_PROJECT
from multi_agent.graph import evaluate_loan_application
from tests.live_helpers import recent, requires_gemini, requires_langsmith, wait_for_runs

pytestmark = requires_gemini

DECISIONS = ("APPROVE", "REJECT", "REQUEST_MORE_INFO")


@pytest.fixture(scope="module")
def seed_run(running_api):
    """One full evaluation of application 1, shared by the E2E tests that inspect different parts of it."""
    return evaluate_loan_application(str(running_api["application_id"]))


def test_tc_01_p5_e2e_01_returns_decision_or_errors(seed_run):
    """TC-01-P5-E2E-01: the pipeline returns a final decision or an error list."""
    assert seed_run["final_decision"] or seed_run["errors"]


def test_tc_01_p5_e2e_02_decision_is_valid(seed_run):
    """TC-01-P5-E2E-02: a valid application ends with one of the three decisions."""
    assert seed_run["errors"] == []
    assert seed_run["final_decision"] in DECISIONS


def test_tc_01_p5_e2e_03_reasoning_present(seed_run):
    """TC-01-P5-E2E-03: the decision comes with written reasoning."""
    assert len(seed_run["reasoning"]) > 20


@requires_langsmith
def test_tc_01_p5_e2e_04_langsmith_multi_agent_trace(running_api):
    """TC-01-P5-E2E-04: the run is recorded in AI-Readiness-POC-01-P5 with a span per agent."""
    since = recent()
    evaluate_loan_application(str(running_api["application_id"]))

    wanted = {"evaluate_loan_application", "data_collector", "risk_assessor", "compliance_checker",
              "decision_maker"}
    runs = wait_for_runs(LANGSMITH_PROJECT, lambda rs: wanted <= {r.name for r in rs}, start_time=since)
    assert wanted <= {r.name for r in runs}, f"missing runs: {wanted - {r.name for r in runs}}"


def test_tc_01_p5_e2e_05_weak_applicant_never_approved(running_api):
    """TC-01-P5-E2E-05: CIBIL 550, unemployed and missing documents can never be approved."""
    result = evaluate_loan_application(str(running_api["weak_application_id"]))

    assert result["final_decision"] in ("REJECT", "REQUEST_MORE_INFO")
    assert result["compliance_check"]["compliance_passed"] is False
    assert result["risk_assessment"]["credit_risk_level"] == "high"


def test_tc_01_p5_e2e_06_compliant_home_loan(running_api):
    """TC-01-P5-E2E-06: a home loan with all 5 documents passes compliance and is not rejected."""
    result = evaluate_loan_application(str(running_api["complete_home_application_id"]))

    check = result["compliance_check"]
    assert check["documents_complete"] is True
    assert check["compliance_passed"] is True
    assert result["final_decision"] in ("APPROVE", "REQUEST_MORE_INFO")


def test_tc_01_p5_e2e_07_messages_recorded(seed_run):
    """TC-01-P5-E2E-07: each agent leaves an {"agent", "message"} entry."""
    assert len(seed_run["messages"]) == 4
    for entry in seed_run["messages"]:
        assert set(entry) == {"agent", "message"}
        assert entry["agent"] and entry["message"]
