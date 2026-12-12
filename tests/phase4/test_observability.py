"""Phase 4 observability tests: TC-01-P4-OBS-01..04."""
import json

from mcp_server.chat_interface import new_session_id, process_message
from mcp_server.config import LANGSMITH_PROJECT
from mcp_server.mcp_app import get_dashboard_summary
from tests.live_helpers import recent, requires_gemini, requires_langsmith, wait_for_runs


def _json_lines(text: str) -> list[dict]:
    lines = []
    for line in text.splitlines():
        try:
            lines.append(json.loads(line))
        except ValueError:
            continue
    return lines


@requires_gemini
@requires_langsmith
def test_tc_01_p4_obs_01_langsmith_trace(running_api, executor):
    """TC-01-P4-OBS-01: a chat turn is recorded as a run in AI-Readiness-POC-01-P4."""
    since = recent()
    process_message("What is the dashboard summary?", new_session_id(), executor)

    runs = wait_for_runs(LANGSMITH_PROJECT, lambda rs: any(r.name == "chat_message" for r in rs),
                         start_time=since, is_root=True)
    assert any(r.name == "chat_message" for r in runs), "No LangSmith trace found for chat_message"


@requires_gemini
@requires_langsmith
def test_tc_01_p4_obs_02_trace_has_session_metadata(running_api, executor):
    """TC-01-P4-OBS-02: the recorded run carries this conversation's session_id in its metadata."""
    session_id = new_session_id()
    since = recent()
    process_message("What is the dashboard summary?", session_id, executor)

    def has_session(runs):
        return any(((r.extra or {}).get("metadata") or {}).get("session_id") == session_id for r in runs)

    runs = wait_for_runs(LANGSMITH_PROJECT, has_session, start_time=since)
    assert has_session(runs), f"No LangSmith run carries session_id={session_id}"


def test_tc_01_p4_obs_03_tool_span_exported(running_api, capsys):
    """TC-01-P4-OBS-03: calling a tool exports an mcp.tool_invoke span with its name and success flag."""
    get_dashboard_summary()
    out = capsys.readouterr().out

    spans = [s for s in _json_lines(out) if s.get("name") == "mcp.tool_invoke"]
    assert spans, "mcp.tool_invoke span not exported"
    attributes = spans[-1]["attributes"]
    assert attributes["mcp.tool_name"] == "get_dashboard_summary"
    assert attributes["mcp.success"] is True


@requires_gemini
def test_tc_01_p4_obs_04_chat_log_has_session_id(running_api, executor, capsys):
    """TC-01-P4-OBS-04: chat_message_received is logged with this conversation's session_id, POC and phase."""
    session_id = new_session_id()

    process_message("Show me all submitted applications", session_id, executor)

    logs = _json_lines(capsys.readouterr().out)
    received = [e for e in logs if e.get("operation") == "chat_message_received"]
    assert received and received[-1]["session_id"] == session_id
    assert received[-1]["poc_id"] == "POC-01" and received[-1]["phase"] == 4
    processed = [e for e in logs if e.get("operation") == "chat_message_processed"]
    assert processed and processed[-1]["session_id"] == session_id
    # tool-level logs and spans carry the session too, via the context variable
    assert any(e.get("operation") == "mcp_tool_invoke" and e.get("session_id") == session_id for e in logs)
