"""Phase 4 MCP server tests: TC-01-P4-MCP-01..08. The tools run against a live, seeded Phase 1 API."""
import asyncio

import pytest

from mcp_server import mcp_app
from mcp_server.mcp_app import (
    get_application_details,
    get_dashboard_summary,
    list_applications_by_filter,
    mcp,
    submit_loan_application,
    update_application_status,
)

TOOL_NAMES = {
    "submit_loan_application", "get_application_details", "update_application_status",
    "list_applications_by_filter", "get_dashboard_summary", "upload_document_metadata",
}


def registered_tool_names() -> set[str]:
    """Names of the tools FastMCP has registered (the listing API differs across fastmcp versions)."""
    if hasattr(mcp, "list_tools"):
        return {t.name for t in asyncio.run(mcp.list_tools())}
    return set(asyncio.run(mcp.get_tools()))


def test_tc_01_p4_mcp_01_server_object():
    """TC-01-P4-MCP-01: the FastMCP server object exists and can run."""
    assert mcp is not None
    assert hasattr(mcp, "run")


def test_tc_01_p4_mcp_02_tools_registered():
    """TC-01-P4-MCP-02: all 6 tool functions exist, stay plain callables, and are registered on `mcp`."""
    for name in TOOL_NAMES:
        assert callable(getattr(mcp_app, name)), f"{name} is not a plain callable"
    assert registered_tool_names() == TOOL_NAMES


def test_tc_01_p4_mcp_03_submit_application(running_api):
    """TC-01-P4-MCP-03: submitting an application returns the created record in 'submitted' status."""
    result = submit_loan_application(running_api["applicant_id"], "personal", 75000.0, 18, "MCP test application")

    assert isinstance(result, dict)
    assert result["id"]
    assert result["status"] == "submitted"


def test_tc_01_p4_mcp_04_get_application(running_api):
    """TC-01-P4-MCP-04: fetching an existing application returns its core fields."""
    result = get_application_details(application_id=running_api["application_id"])

    assert isinstance(result, dict)
    for key in ("id", "status", "loan_type"):
        assert key in result


def test_tc_01_p4_mcp_05_update_status(running_api):
    """TC-01-P4-MCP-05: a status update goes through the API and is reflected on the record."""
    new_app = submit_loan_application(running_api["applicant_id"], "auto", 250000.0, 24, "MCP status test")

    result = update_application_status(new_app["id"], "under_review", "MCP test status update")

    assert isinstance(result, dict)
    assert result["status"] == "under_review"
    assert result["status_history"][-1]["remarks"] == "MCP test status update"


def test_tc_01_p4_mcp_06_list_with_filter(running_api):
    """TC-01-P4-MCP-06: filtered listing returns a paged dict containing only matching applications."""
    result = list_applications_by_filter(status="submitted", loan_type="", page=1, limit=5)

    assert isinstance(result, (dict, list))
    assert {"items", "page", "limit", "total_count"} <= set(result)
    assert result["items"] and all(item["status"] == "submitted" for item in result["items"])


def test_tc_01_p4_mcp_07_dashboard_summary(running_api):
    """TC-01-P4-MCP-07: the dashboard tool returns the portfolio totals."""
    result = get_dashboard_summary()

    assert "total_applications" in result
    assert result["total_applications"] >= 2


def test_tc_01_p4_mcp_08_errors_never_raise(running_api, monkeypatch):
    """TC-01-P4-MCP-08: a missing record, bad input and an unreachable API all come back as {"error": ...}."""
    missing = get_application_details(application_id=99999)
    assert "error" in missing and missing["status_code"] == 404

    invalid = submit_loan_application(running_api["applicant_id"], "personal", 5000.0, 18, "below minimum amount")
    assert "error" in invalid and invalid["status_code"] == 422

    monkeypatch.setenv("API_BASE_URL", "http://127.0.0.1:9/api/v1")
    unreachable = get_dashboard_summary()
    assert "error" in unreachable and "unavailable" in unreachable["error"].lower()
