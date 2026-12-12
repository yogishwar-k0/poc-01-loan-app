"""Phase 4 chat tests: TC-01-P4-CHAT-01..06 (real Gemini calls against the live seeded API)."""
import pytest

from mcp_server.chat_interface import SESSION_HISTORIES, new_session_id, process_message
from tests.live_helpers import requires_gemini


def test_tc_01_p4_chat_01_executor_builds(executor):
    """TC-01-P4-CHAT-01: build_executor() returns an AgentExecutor over the 6 MCP tools."""
    from langchain_classic.agents import AgentExecutor

    assert isinstance(executor, AgentExecutor)
    assert hasattr(executor, "invoke")
    assert len(executor.tools) == 6


@requires_gemini
def test_tc_01_p4_chat_02_dashboard_question(running_api, executor):
    """TC-01-P4-CHAT-02: a plain-language question gets a non-empty answer."""
    result = process_message("What is the dashboard summary?", "test-session-01", executor)

    assert isinstance(result["output"], str) and result["output"].strip()


def test_tc_01_p4_chat_03_session_id_helper():
    """TC-01-P4-CHAT-03: session IDs are 8 alphanumeric characters and unique per conversation."""
    ids = {new_session_id() for _ in range(20)}

    assert len(ids) == 20
    assert all(len(i) == 8 and i.isalnum() for i in ids)


@requires_gemini
def test_tc_01_p4_chat_04_history_tracks_turns_in_order(running_api, executor):
    """TC-01-P4-CHAT-04: the session history records user and assistant turns in order."""
    session_id = new_session_id()

    process_message("Show me all submitted applications", session_id, executor)
    process_message("How many are there?", session_id, executor)

    history = SESSION_HISTORIES[session_id]
    assert [turn["role"] for turn in history] == ["user", "assistant", "user", "assistant"]
    assert history[0]["content"] == "Show me all submitted applications"
    assert history[2]["content"] == "How many are there?"


@requires_gemini
def test_tc_01_p4_chat_05_intermediate_steps_expose_tools(running_api, executor):
    """TC-01-P4-CHAT-05: each intermediate step is an (action, observation) pair with a string tool name."""
    result = process_message("Get details of application number 1", new_session_id(), executor)

    assert result["intermediate_steps"], "the agent should have used a tool"
    for action, observation in result["intermediate_steps"]:
        assert isinstance(action.tool, str) and action.tool
        assert observation is not None


def test_tc_01_p4_chat_06_empty_message_handled(executor):
    """TC-01-P4-CHAT-06: an empty message gets a gentle reply, no tool calls and no history entry."""
    session_id = new_session_id()

    result = process_message("", session_id, executor)

    assert result["output"]
    assert result["intermediate_steps"] == []
    assert SESSION_HISTORIES[session_id] == []
