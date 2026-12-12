"""Regression test (beyond the 25 contract cases): the Streamlit chat must keep its session history across reruns.

`streamlit run` re-executes the script file on every interaction; if the module-level SESSION_HISTORIES were
recreated each time, follow-ups like "Approve it" would silently lose their context. This drives the real
script with AppTest and a stub model, so it needs no Gemini calls.
"""
import pytest
from streamlit.testing.v1 import AppTest

from mcp_server import chat_interface
from mcp_server.chat_interface import SESSION_HISTORIES


class StubExecutor:
    def __init__(self):
        self.inputs: list[str] = []

    def invoke(self, payload, config=None):
        self.inputs.append(payload["input"])
        return {"output": f"stub answer {len(self.inputs)}", "intermediate_steps": []}


def test_streamlit_chat_keeps_history_across_reruns(running_api, monkeypatch):
    import streamlit as st

    stub = StubExecutor()
    monkeypatch.setattr(chat_interface, "build_executor", lambda: stub)
    monkeypatch.setattr(chat_interface, "google_api_key", lambda: "stub-key")
    st.cache_resource.clear()
    script = str(chat_interface.__file__)

    at = AppTest.from_file(script, default_timeout=60).run()
    assert not at.exception
    session_id = at.session_state["session_id"]

    at.chat_input[0].set_value("Show application 1").run()
    at.chat_input[0].set_value("Approve it").run()

    assert not at.exception
    assert [t["role"] for t in SESSION_HISTORIES[session_id]] == ["user", "assistant", "user", "assistant"]
    assert "Show application 1" in stub.inputs[1], "the second turn must carry the first turn as context"
    assert len(at.session_state["messages"]) == 4
    SESSION_HISTORIES.pop(session_id, None)
    st.cache_resource.clear()
