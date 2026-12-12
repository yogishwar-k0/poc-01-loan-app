"""Phase 5 state tests: TC-01-P5-STATE-01..04 (no API or LLM needed)."""
from copy import deepcopy

from multi_agent.agents.compliance_checker import compliance_checker
from multi_agent.common import update
from multi_agent.state import LoanProcessingState, initial_state

REQUIRED_KEYS = {
    "application_id", "applicant_data", "application_data", "documents", "risk_assessment", "compliance_check",
    "final_decision", "reasoning", "messages", "current_agent", "errors",
}


def test_tc_01_p5_state_01_all_required_keys():
    """TC-01-P5-STATE-01: the state schema declares all 11 required fields."""
    assert REQUIRED_KEYS <= set(LoanProcessingState.__annotations__)
    assert len(LoanProcessingState.__annotations__) == 11


def test_tc_01_p5_state_02_initial_state_is_empty():
    """TC-01-P5-STATE-02: a fresh state holds empty dicts, lists and strings (plus the application ID)."""
    state = initial_state("7")

    assert state["application_id"] == "7"
    assert set(state) == REQUIRED_KEYS
    for key in ("applicant_data", "application_data", "risk_assessment", "compliance_check"):
        assert state[key] == {}
    for key in ("documents", "messages", "errors"):
        assert state[key] == []
    for key in ("final_decision", "reasoning", "current_agent"):
        assert state[key] == ""


def test_tc_01_p5_state_03_updates_do_not_mutate():
    """TC-01-P5-STATE-03: `{**state, ...}` and the update helper leave the original state untouched."""
    state = initial_state("1")
    snapshot = deepcopy(state)

    copy = {**state, "final_decision": "APPROVE"}
    updated = update(state, "risk_assessor", "scored", reasoning="because")

    assert state == snapshot
    assert copy["final_decision"] == "APPROVE" and copy["application_id"] == "1"
    assert updated["messages"] == [{"agent": "risk_assessor", "message": "scored"}]
    assert updated["current_agent"] == "risk_assessor" and updated["reasoning"] == "because"
    assert state["messages"] == []


def test_tc_01_p5_state_04_downstream_agent_preserves_data():
    """TC-01-P5-STATE-04: compliance_checker keeps the applicant data an earlier agent collected."""
    applicant = {"id": 1, "name": "Ravi Kumar", "credit_score": 760}
    state = {
        **initial_state("1"),
        "applicant_data": applicant,
        "application_data": {"loan_type": "personal", "amount_requested": 100000.0},
        "documents": [{"doc_type": "id_proof", "verified": True}],
        "messages": [{"agent": "data_collector", "message": "loaded"}],
    }

    result = compliance_checker(state)

    assert result["applicant_data"] == applicant
    assert result["messages"][0] == {"agent": "data_collector", "message": "loaded"}
    assert result["messages"][-1]["agent"] == "compliance_checker"
