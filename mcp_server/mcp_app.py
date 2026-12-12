"""FastMCP server exposing 6 loan-management tools over the Phase 1 REST API (AGENTS.md section 7.1).

Run as an MCP server:   python -m mcp_server.mcp_app            (stdio, for MCP clients)
                        python -m mcp_server.mcp_app --http      (http://MCP_SERVER_HOST:MCP_SERVER_PORT/mcp)

The 6 tools are plain Python functions registered on `mcp` without replacing the function binding,
so they can be both discovered through MCP and called directly from tests and the LangChain adapters.
Every tool returns a dict and never raises: HTTP 4xx/5xx and connection failures come back as
`{"error": ...}`.
"""
import json
import os
import time
from contextvars import ContextVar

import requests

import mcp_server  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from agent.config import api_base, api_timeout, api_token
from fastmcp import FastMCP

from app.config import get_poc_id
from app.utils.logging_config import get_logger
from app.utils.otel_config import get_tracer

mcp = FastMCP("Loan Application Management MCP Server")

# The chat layer sets this so every `mcp.tool_invoke` span can be tied to its conversation.
current_session_id: ContextVar[str] = ContextVar("mcp_session_id", default="")

# Set by the chat while a turn runs: {"message": the user's current message, "evidence": recent USER text}.
# The write guard in mcp_client checks tool calls against it; None (direct calls, other MCP clients) = no guard.
write_context: ContextVar[dict | None] = ContextVar("mcp_write_context", default=None)


def _error_text(response: requests.Response) -> str:
    """Turn a FastAPI error body (string detail or a 422 list) into one readable sentence."""
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = response.text[:200]
    if isinstance(detail, list):
        detail = "; ".join(
            f"{'.'.join(str(p) for p in e.get('loc', [])[1:])}: {e.get('msg')}".lstrip(": ") for e in detail
        )
    return str(detail or f"HTTP {response.status_code}")


def _api(tool_name: str, method: str, path: str, params: dict | None = None, body: dict | None = None,
         tool_input: dict | None = None) -> dict:
    """Call the Phase 1 API for one tool. `API_BASE_URL` / `API_JWT_TOKEN` are read at call time.

    Wraps the call in an `mcp.tool_invoke` span (+ `mcp.response`), logs it, and never raises.
    """
    base = api_base()
    token = api_token()
    log = get_logger("mcp.server").bind(poc_id=get_poc_id(), phase=4)
    tracer = get_tracer("mcp.server")
    session_id = current_session_id.get()
    start = time.perf_counter()

    with tracer.start_as_current_span("mcp.tool_invoke") as span:
        span.set_attribute("mcp.tool_name", tool_name)
        span.set_attribute("mcp.session_id", session_id)
        span.set_attribute("mcp.input", json.dumps(tool_input or {}, default=str)[:500])
        result: dict
        try:
            response = requests.request(
                method, f"{base}{path}", params=params, json=body, timeout=api_timeout(),
                headers={"Authorization": f"Bearer {token}"} if token else {},
            )
        except (requests.ConnectionError, requests.Timeout) as exc:
            result = {"error": f"Loan API is unavailable at {base} ({type(exc).__name__}). Start the backend and try again."}
        except requests.RequestException as exc:
            result = {"error": f"Loan API request failed: {exc}"}
        else:
            if response.ok:
                try:
                    result = response.json()
                except ValueError:
                    result = {"error": "Loan API returned a non-JSON response."}
            elif response.status_code == 401:
                result = {"error": "Loan API rejected the credentials (401). Set API_JWT_TOKEN to a valid token.",
                          "status_code": 401}
            elif response.status_code == 403:
                result = {"error": f"Not permitted: {_error_text(response)}", "status_code": 403}
            else:
                result = {"error": _error_text(response), "status_code": response.status_code}

        success = "error" not in result
        span.set_attribute("mcp.success", success)
        with tracer.start_as_current_span("mcp.response") as response_span:
            response_span.set_attribute("mcp.tool_name", tool_name)
            response_span.set_attribute("mcp.response_length", len(json.dumps(result, default=str)))

    log.info("mcp_tool_invoked", operation="mcp_tool_invoke", tool_name=tool_name, session_id=session_id,
             tool_input=json.dumps(tool_input or {}, default=str)[:200], status="success" if success else "error",
             error=None if success else str(result.get("error"))[:200],
             duration_ms=round((time.perf_counter() - start) * 1000, 2))
    return result


# --------------------------------------------------------------------------- tools (plain functions)


def submit_loan_application(applicant_id: int, loan_type: str, amount_requested: float, tenure_months: int,
                            purpose: str) -> dict:
    """Submit a new loan application for an existing applicant. loan_type is personal, home or auto;
    amount_requested is in rupees (10,000 to 1,00,00,000); tenure_months is 6 to 360. Returns the created
    application, which starts in the 'submitted' status."""
    body = {"applicant_id": applicant_id, "loan_type": loan_type, "amount_requested": amount_requested,
            "tenure_months": tenure_months, "purpose": purpose}
    return _api("submit_loan_application", "POST", "/applications", body=body, tool_input=body)


def get_application_details(application_id: int) -> dict:
    """Get one loan application by ID, including the applicant, uploaded documents and the full
    status history."""
    return _api("get_application_details", "GET", f"/applications/{application_id}",
                tool_input={"application_id": application_id})


def update_application_status(application_id: int, new_status: str, remarks: str) -> dict:
    """Move an application to a new status: submitted -> under_review -> approved or rejected -> disbursed.
    Skipping or reversing steps is refused. remarks records the reason (required when rejecting)."""
    body = {"new_status": new_status, "remarks": remarks or None}
    return _api("update_application_status", "PATCH", f"/applications/{application_id}/status", body=body,
                tool_input={"application_id": application_id, **body})


def list_applications_by_filter(status: str = "", loan_type: str = "", page: int = 1, limit: int = 10) -> dict:
    """List applications, newest first, optionally filtered by status (submitted, under_review, approved,
    rejected, disbursed) and/or loan_type (personal, home, auto). Returns items, page, limit and total_count."""
    params = {"page": page, "limit": limit}
    if status:
        params["status"] = status
    if loan_type:
        params["loan_type"] = loan_type
    return _api("list_applications_by_filter", "GET", "/applications", params=params, tool_input=params)


def get_dashboard_summary() -> dict:
    """Get portfolio totals: total applications, counts by status and by loan type, and the total amount
    requested."""
    return _api("get_dashboard_summary", "GET", "/dashboard/summary", tool_input={})


def upload_document_metadata(application_id: int, doc_type: str, file_name: str) -> dict:
    """Record a document against an application. doc_type is id_proof, income_proof, bank_statement,
    property_docs or employment_letter. Only metadata is stored (no file content)."""
    body = {"doc_type": doc_type, "file_name": file_name}
    return _api("upload_document_metadata", "POST", f"/applications/{application_id}/documents", body=body,
                tool_input={"application_id": application_id, **body})


TOOL_FUNCTIONS = [
    submit_loan_application,
    get_application_details,
    update_application_status,
    list_applications_by_filter,
    get_dashboard_summary,
    upload_document_metadata,
]

# Register each function with FastMCP. The decorator's return value is deliberately discarded: in some
# fastmcp versions it is a non-callable FunctionTool, and the module-level names must stay plain functions.
_register = mcp.tool()
for _fn in TOOL_FUNCTIONS:
    _register(_fn)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Loan Application Management MCP server")
    parser.add_argument("--http", action="store_true", help="serve over HTTP instead of stdio")
    args = parser.parse_args()
    if args.http:
        host = os.getenv("MCP_SERVER_HOST", "127.0.0.1")
        port = int(os.getenv("MCP_SERVER_PORT", "8080"))
        get_logger("mcp.server").info(
            "mcp_server_starting", operation="mcp_server_start", host=host, port=port,
            tool_count=len(TOOL_FUNCTIONS), poc_id=get_poc_id(), phase=4,
        )
        mcp.run(transport="http", host=host, port=port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
