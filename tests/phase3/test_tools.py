"""Phase 3 tool-definition tests: TC-01-P3-TOOL-01..04."""
from agent.tools import (
    get_applicant_details,
    get_application_details,
    get_dashboard_summary,
    list_applications,
    search_loan_policy,
)

ALL_TOOLS = [get_application_details, list_applications, get_dashboard_summary, search_loan_policy,
             get_applicant_details]
EXPECTED_NAMES = {"get_application_details", "list_applications", "get_dashboard_summary", "search_loan_policy",
                  "get_applicant_details"}


def test_tc_01_p3_tool_01_tools_have_names_and_descriptions():
    """TC-01-P3-TOOL-01: every tool has a name and a meaningful description."""
    for t in ALL_TOOLS:
        assert t.name
        assert len(t.description) > 10
        assert "use this when" in t.description.lower(), f"{t.name} lacks 'Use this when' guidance"


def test_tc_01_p3_tool_02_agent_registers_all_tools(executor):
    """TC-01-P3-TOOL-02: build_agent() exposes exactly the 5 required tools."""
    assert {t.name for t in executor.tools} == EXPECTED_NAMES


def test_tc_01_p3_tool_03_description_quality():
    """TC-01-P3-TOOL-03: get_application_details explains when to use it (>= 50 chars)."""
    description = get_application_details.description
    assert len(description) >= 50
    assert any(phrase in description.lower() for phrase in ("use this", "when the user", "use when"))


def test_tc_01_p3_tool_04_accepts_string_input(running_api):
    """TC-01-P3-TOOL-04: get_application_details takes a plain string ID and returns a string."""
    result = get_application_details.invoke(str(running_api["application_id"]))
    assert isinstance(result, str)
