"""Phase 3 tool-execution tests: TC-01-P3-EXEC-01..06 (live API; EXEC-04 also calls Gemini)."""
from agent.tools import get_application_details, get_dashboard_summary, list_applications, search_loan_policy
from tests.live_helpers import requires_gemini


def test_tc_01_p3_exec_01_application_details_formatted(running_api):
    """TC-01-P3-EXEC-01: details come back as labelled lines."""
    result = get_application_details.invoke(str(running_api["application_id"]))

    for label in ("Application ID", "Loan Type", "Status"):
        assert label in result
    assert "submitted" in result


def test_tc_01_p3_exec_02_list_applications_with_filter(running_api):
    """TC-01-P3-EXEC-02: listing with a status filter returns only matching applications."""
    from agent.tools import _parse_filters

    result = list_applications.invoke({"status": "submitted", "loan_type": ""})

    assert isinstance(result, str) and result
    assert "status=submitted" in result
    assert "under_review" not in result
    assert _parse_filters("all loans", "") == ("", "", None)
    assert _parse_filters("pending review", "") == ("under_review", "", None)
    assert _parse_filters("pending", "") == ("submitted", "", None)


def test_tc_01_p3_exec_03_dashboard_summary(running_api):
    """TC-01-P3-EXEC-03: the dashboard tool accepts empty input and reports totals."""
    result = get_dashboard_summary.invoke({})

    assert "Dashboard Summary" in result
    assert "Total Applications: 2" in result


@requires_gemini
def test_tc_01_p3_exec_04_policy_search(running_api):
    """TC-01-P3-EXEC-04: the policy tool answers from the Phase 2 manual."""
    result = search_loan_policy.invoke("What documents are required for a personal loan?").lower()

    assert any(term in result for term in ("id_proof", "id proof", "income", "bank"))


def test_tc_01_p3_exec_05_missing_application_handled(running_api):
    """TC-01-P3-EXEC-05: an unknown ID returns a 'not found' message instead of raising."""
    result = get_application_details.invoke("99999").lower()

    assert "not found" in result or "error" in result


def test_tc_01_p3_exec_06_api_unavailable_handled(running_api, monkeypatch):
    """TC-01-P3-EXEC-06: with the API unreachable, the tool reports it instead of raising."""
    monkeypatch.setenv("API_BASE_URL", "http://localhost:9999/api/v1")

    result = get_application_details.invoke("1").lower()

    assert any(term in result for term in ("unavailable", "error", "connection"))
