"""Phase 5 agent tests: TC-01-P5-AGENT-01..08. The risk and decision agents call Gemini for their prose."""
from multi_agent.agents.compliance_checker import compliance_checker
from multi_agent.agents.data_collector import data_collector
from multi_agent.agents.decision_maker import decide, decision_maker
from multi_agent.agents.risk_assessor import risk_assessor
from multi_agent.state import initial_state
from tests.live_helpers import requires_gemini


def personal_state(documents):
    return {**initial_state("1"),
            "application_data": {"loan_type": "personal", "amount_requested": 500000.0, "tenure_months": 36},
            "documents": [{"doc_type": d, "verified": True} for d in documents]}


def test_tc_01_p5_agent_01_data_collector_loads_application(running_api):
    """TC-01-P5-AGENT-01: for an existing application the collector fills the data fields."""
    result = data_collector(initial_state(str(running_api["application_id"])))

    assert result["current_agent"] == "data_collector"
    assert result["application_data"]["id"] == running_api["application_id"]
    assert result["applicant_data"]["name"] == "Ravi Kumar"
    assert len(result["documents"]) == 3
    assert result["errors"] == []


def test_tc_01_p5_agent_02_data_collector_missing_application(running_api):
    """TC-01-P5-AGENT-02: an unknown application is recorded as a 'not found' error."""
    result = data_collector(initial_state("99999"))

    assert any("not found" in error.lower() for error in result["errors"])
    assert result["current_agent"] == "data_collector"
    assert result["application_data"] == {}


@requires_gemini
def test_tc_01_p5_agent_03_risk_assessor_scores(running_api):
    """TC-01-P5-AGENT-03: the risk assessor produces a 0-100 score and a valid credit risk level."""
    state = data_collector(initial_state(str(running_api["application_id"])))

    risk = risk_assessor(state)["risk_assessment"]

    assert 0 <= risk["overall_risk_score"] <= 100
    assert risk["credit_risk_level"] in ("low", "medium", "high")
    assert risk["emi_amount"] == 16607.15  # 5,00,000 at 12% over 36 months
    assert len(risk["risk_summary"]) > 20


@requires_gemini
def test_tc_01_p5_agent_04_risk_assessor_flags_weak_profile(running_api):
    """TC-01-P5-AGENT-04: CIBIL 550, unemployed, low income is flagged as high credit risk with a capped score."""
    state = data_collector(initial_state(str(running_api["weak_application_id"])))

    risk = risk_assessor(state)["risk_assessment"]

    assert risk["credit_risk_level"] in ("medium", "high")
    assert risk["credit_risk_level"] == "high"
    assert risk["employment_risk"] == "high"
    assert risk["overall_risk_score"] <= 70


def test_tc_01_p5_agent_05_compliance_passes_with_all_documents():
    """TC-01-P5-AGENT-05: a personal loan with its 3 documents and a normal amount passes compliance."""
    result = compliance_checker(personal_state(["id_proof", "income_proof", "bank_statement"]))["compliance_check"]

    assert result["documents_complete"] is True
    assert result["amount_within_limit"] is True
    assert result["compliance_passed"] is True
    assert result["missing_documents"] == []


def test_tc_01_p5_agent_06_compliance_flags_missing_documents():
    """TC-01-P5-AGENT-06: a home loan with only an ID proof lists what is missing and fails."""
    state = {**personal_state(["id_proof"]),
             "application_data": {"loan_type": "home", "amount_requested": 3000000.0, "tenure_months": 240}}

    result = compliance_checker(state)["compliance_check"]

    assert result["documents_complete"] is False
    assert "property_docs" in result["missing_documents"]
    assert len(result["missing_documents"]) >= 3
    assert result["compliance_passed"] is False


@requires_gemini
def test_tc_01_p5_agent_07_decision_for_low_risk_compliant_case():
    """TC-01-P5-AGENT-07: a low-risk, compliant case is approved (or sent for more info) with a reason."""
    state = {
        **initial_state("1"),
        "risk_assessment": {"debt_to_income_ratio": 0.27, "emi_amount": 16607.0, "emi_affordability": "yes",
                            "credit_risk_level": "low", "employment_risk": "low", "overall_risk_score": 100.0,
                            "risk_summary": "Low risk."},
        "compliance_check": {"documents_complete": True, "missing_documents": [], "kyc_verified": True,
                             "amount_within_limit": True, "age_eligible": True, "compliance_passed": True,
                             "compliance_notes": "All documents on file."},
    }

    result = decision_maker(state)

    assert result["final_decision"] in ("APPROVE", "REQUEST_MORE_INFO")
    assert len(result["reasoning"]) > 10
    assert result["current_agent"] == "decision_maker"


@requires_gemini
def test_tc_01_p5_agent_08_never_approves_failed_compliance():
    """TC-01-P5-AGENT-08: failed compliance plus high risk is never approved; the rule table is exact."""
    failed = {
        **initial_state("3"),
        "risk_assessment": {"debt_to_income_ratio": 0.9, "emi_amount": 9000.0, "emi_affordability": "no",
                            "credit_risk_level": "high", "employment_risk": "high", "overall_risk_score": 35.0,
                            "risk_summary": "High risk."},
        "compliance_check": {"documents_complete": False, "missing_documents": ["income_proof"],
                             "kyc_verified": False, "amount_within_limit": True, "age_eligible": True,
                             "compliance_passed": False, "compliance_notes": "Missing documents: income_proof."},
    }
    assert decision_maker(failed)["final_decision"] in ("REJECT", "REQUEST_MORE_INFO")

    # The guardrails themselves, on the boundaries (no model involved).
    ok = {"amount_within_limit": True, "age_eligible": True, "compliance_passed": True}
    risk = lambda score, affordable="yes": {"overall_risk_score": score, "emi_affordability": affordable}  # noqa: E731
    assert decide(risk(60), ok)[0] == "APPROVE"
    assert decide(risk(59), ok)[0] == "REQUEST_MORE_INFO"
    assert decide(risk(40), ok)[0] == "REQUEST_MORE_INFO"
    assert decide(risk(39), ok)[0] == "REJECT"
    assert decide(risk(90, "no"), ok)[0] == "REQUEST_MORE_INFO"
    assert decide(risk(95), {**ok, "compliance_passed": False})[0] == "REQUEST_MORE_INFO"
    assert decide(risk(95), {**ok, "compliance_passed": False, "amount_within_limit": False})[0] == "REJECT"
    assert decide({}, {})[0] == "REJECT"  # nothing known: never approve
