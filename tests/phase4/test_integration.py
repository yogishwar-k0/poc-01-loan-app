"""Phase 4 integration tests: TC-01-P4-INT-01..07 (MCP tools adapted for LangChain, real Gemini calls)."""
import pytest

from mcp_server.chat_interface import MCP_TOOLS, SESSION_HISTORIES, new_session_id, process_message
from mcp_server.mcp_app import upload_document_metadata
from tests.live_helpers import requires_gemini
from tests.phase4.conftest import tools_called

EXPECTED_NAMES = {
    "submit_loan_application", "get_application_details", "update_application_status",
    "list_applications_by_filter", "get_dashboard_summary", "upload_document_metadata",
}


def test_tc_01_p4_int_01_langchain_tools(running_api):
    """TC-01-P4-INT-01: the MCP tools are adapted as exactly 6 LangChain tools that accept agent-style input."""
    assert len(MCP_TOOLS) == 6
    assert {t.name for t in MCP_TOOLS} == EXPECTED_NAMES

    # A text ReAct agent sends one string; multi-field and scalar forms must both be understood.
    by_name = {t.name: t for t in MCP_TOOLS}
    assert '"status": "submitted"' in by_name["get_application_details"].invoke(
        f'{{"application_id": {running_api["application_id"]}}}')
    listing = by_name["list_applications_by_filter"].invoke("under_review")
    assert '"status": "under_review"' in listing and '"status": "submitted"' not in listing
    assert "error" in by_name["get_application_details"].invoke("not a number")  # bad input -> message, no raise

    # Write guard: allows explicit single-turn ("under_review"), 2-turn follow-ups and pronoun IDs from history,
    # while blocking mid-turn prompt injection when the user only asked to view data or named a different ID.
    from mcp_server import mcp_app
    from mcp_server.mcp_client import write_guard

    def _guard(tool: str, args: dict, message: str, prev_user: str = "", evidence: str | None = None):
        tok = mcp_app.write_context.set({
            "message": message,
            "prev_user": prev_user,
            "evidence": evidence if evidence is not None else f"{prev_user} {message}".strip(),
        })
        try:
            return write_guard(tool, args)
        finally:
            mcp_app.write_context.reset(tok)

    assert _guard("update_application_status", {"application_id": 1, "new_status": "under_review"},
                  "Move application 1 to under_review") is None
    assert _guard("update_application_status", {"application_id": 2, "new_status": "rejected"},
                  "Credit score is below 650", prev_user="Reject application 2") is None
    assert _guard("submit_loan_application", {"applicant_id": 1},
                  "24 months for home renovation", prev_user="Submit a personal loan for applicant 1") is None
    assert _guard("update_application_status", {"application_id": 1, "new_status": "under_review"},
                  "Move it to under review", evidence="Assistant: Application 1 is submitted. Move it to under review") is None
    assert _guard("update_application_status", {"application_id": 5, "new_status": "approved"},
                  "Show application 5") is not None
    assert _guard("update_application_status", {"application_id": 3, "new_status": "approved"},
                  "Approve application 2") is not None


@requires_gemini
def test_tc_01_p4_int_02_list_by_filter(running_api, executor):
    """TC-01-P4-INT-02: 'Show me all submitted applications' uses the list tool."""
    result = process_message("Show me all submitted applications", new_session_id(), executor)

    assert "list_applications_by_filter" in tools_called(result)


@requires_gemini
def test_tc_01_p4_int_03_application_details(running_api, executor):
    """TC-01-P4-INT-03: 'Get details of application number 1' uses the details tool."""
    result = process_message("Get details of application number 1", new_session_id(), executor)

    assert "get_application_details" in tools_called(result)


@requires_gemini
def test_tc_01_p4_int_04_output_routed_to_caller(running_api, executor):
    """TC-01-P4-INT-04: the tool result comes back to the caller as a non-empty string answer."""
    result = process_message("What is the dashboard summary?", new_session_id(), executor)

    assert isinstance(result["output"], str) and len(result["output"]) > 10
    assert "get_dashboard_summary" in tools_called(result)


@requires_gemini
def test_tc_01_p4_int_05_multi_turn_context(running_api, executor):
    """TC-01-P4-INT-05: a follow-up that says only 'it' still refers to the application from the first turn."""
    session_id = new_session_id()
    application_id = running_api["application_id"]

    process_message(f"Show application {application_id}", session_id, executor)
    follow_up = process_message("What loan type and amount is it for?", session_id, executor)

    output = follow_up["output"].lower()
    assert "personal" in output, output
    assert any(amount in output for amount in ("5,00,000", "500000", "500,000")), output
    assert len(SESSION_HISTORIES[session_id]) == 4


@requires_gemini
def test_tc_01_p4_int_06_compound_query(running_api, executor):
    """TC-01-P4-INT-06: one message needing two lookups runs a tool chain covering both."""
    result = process_message(
        f"Give me the dashboard summary and the details of application {running_api['application_id']}.",
        new_session_id(), executor,
    )

    assert len(result["intermediate_steps"]) >= 1
    assert {"get_dashboard_summary", "get_application_details"} <= set(tools_called(result))


def test_tc_01_p4_int_07_upload_document(running_api):
    """TC-01-P4-INT-07: recording a document returns the stored record (unverified) without raising."""
    result = upload_document_metadata(running_api["application_id"], "id_proof", "test_aadhaar.pdf")

    assert isinstance(result, dict)
    assert result["file_name"] == "test_aadhaar.pdf"
    assert result["doc_type"] == "id_proof"
    assert result["verified"] is False
