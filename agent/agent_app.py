"""Phase 3 loan agent UI (Streamlit, port 8501).

Run from the repo root with the Phase 1 API running:  streamlit run agent/agent_app.py
The agent reads live applications through the API and answers policy questions from the manual.
Look and feel come from ui_kit (AGENTS.md section 12).
"""
import os
import sys
import uuid
from pathlib import Path

import requests
import streamlit as st

# `streamlit run` puts only this script's folder on sys.path; `agent`, `rag` and `ui_kit` live at the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.agent import build_agent, run_agent  # noqa: E402
from agent.config import agent_model, api_base, api_token  # noqa: E402
from ui_kit import LOGO, LOGO_MARK, apply_theme, card, empty_state, page_header  # noqa: E402

SAMPLE_QUERIES = [
    "What is the status of application 1?",
    "How many applications are pending review?",
    "Give me the dashboard summary.",
    "What is the minimum CIBIL score for a home loan?",
    "What is the credit score of the applicant on application 1?",
]
TOOL_LABELS = {
    "get_application_details": "Application lookup",
    "list_applications": "Application search",
    "get_dashboard_summary": "Dashboard summary",
    "search_loan_policy": "Policy search",
    "get_applicant_details": "Applicant lookup",
}
HISTORY_TURNS = 3  # recent exchanges passed to the agent so follow-ups ("and its applicant?") resolve


@st.cache_resource(show_spinner="Starting the agent…")
def _cached_agent(model: str):
    # The argument only keys the cache, so a model change builds a fresh agent.
    return build_agent()


def _api_root() -> str:
    return api_base().removesuffix("/api/v1")


@st.cache_data(ttl=15, show_spinner=False)
def connection_status(base: str, token: str) -> str:
    """'ok', 'offline' or 'unauthorized'. Cached briefly; keyed on the settings that affect it."""
    try:
        requests.get(f"{base.removesuffix('/api/v1')}/health", timeout=3).raise_for_status()
    except requests.RequestException:
        return "offline"
    if not token:
        return "unauthorized"
    try:
        me = requests.get(f"{base}/auth/me", headers={"Authorization": f"Bearer {token}"}, timeout=3)
    except requests.RequestException:
        return "offline"
    return "ok" if me.ok else "unauthorized"


def sign_in_form() -> None:
    with st.form("api-sign-in"):
        st.caption("Sign in to the loan API so the agent can read live applications.")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in", width="stretch"):
            try:
                response = requests.post(f"{api_base()}/auth/login", json={"email": email, "password": password},
                                         timeout=10)
            except requests.RequestException:
                st.error("The loan API is not reachable.", icon=":material/error:")
                return
            if response.ok:
                # Tools read API_JWT_TOKEN at call time, so this takes effect immediately.
                os.environ["API_JWT_TOKEN"] = response.json()["access_token"]
                connection_status.clear()
                st.rerun()
            st.error("Sign-in failed. Check the email and password.", icon=":material/error:")


def _agent_input(question: str) -> str:
    """The question, prefixed with the last few exchanges so the agent can resolve follow-ups."""
    recent = st.session_state.messages[-2 * HISTORY_TURNS:]
    if not recent:
        return question
    history = "\n".join(f"{m['role'].title()}: {m['content'][:500]}" for m in recent)
    return f"Conversation so far:\n{history}\n\nCurrent question: {question}"


def _tool_steps(steps: list[dict]) -> None:
    if not steps:
        return
    names = [TOOL_LABELS.get(s["tool"], s["tool"]) for s in steps]
    title = f"Used {len(steps)} tool{'s' if len(steps) != 1 else ''}: {', '.join(dict.fromkeys(names))}"
    with st.expander(title, icon=":material/build:"):
        for i, step in enumerate(steps, 1):
            st.caption(f"Step {i} · {TOOL_LABELS.get(step['tool'], step['tool'])} · input: {step['input'] or '—'}")
            st.code(step["output"][:1500], language=None, wrap_lines=True)


def ask(question: str) -> None:
    executor = _cached_agent(agent_model())
    agent_input = _agent_input(question)
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(question)
    with st.chat_message("assistant", avatar=":material/account_balance:"):
        with st.spinner("Working on it…"):
            try:
                result = run_agent(agent_input, executor)
            except Exception as exc:  # noqa: BLE001
                result = None
                st.error("The agent could not reach the language model. Check GOOGLE_API_KEY and network access, "
                         f"then try again. ({type(exc).__name__})", icon=":material/error:")
        if result:
            steps = [{"tool": a.tool, "input": str(a.tool_input), "output": str(o)}
                     for a, o in result["intermediate_steps"] if a.tool != "_Exception"]
            st.markdown(result["output"])
            _tool_steps(steps)
            st.session_state.messages.append({"role": "assistant", "content": result["output"], "steps": steps})


def main() -> None:
    st.set_page_config(page_title="LAMS · Loan assistant", page_icon=LOGO_MARK, layout="wide")
    apply_theme()
    st.logo(LOGO, icon_image=LOGO_MARK, size="large")
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("session_id", uuid.uuid4().hex[:8])
    status = connection_status(api_base(), api_token())

    with st.sidebar:
        if status == "ok":
            st.success("Connected to the loan API", icon=":material/check_circle:")
        elif status == "offline":
            st.error(f"Loan API offline at {_api_root()}. Start it with "
                     "`uvicorn app.main:app --app-dir backend --port 8000`.", icon=":material/cloud_off:")
        else:
            st.warning("Not signed in to the loan API.", icon=":material/lock:")
            sign_in_form()
        st.caption("Try asking")
        for q in SAMPLE_QUERIES:
            if st.button(q, key=f"sample_{q}", width="stretch", type="tertiary"):
                st.session_state.pending_question = q
        st.divider()
        if st.button("New conversation", icon=":material/refresh:", width="stretch"):
            st.session_state.messages = []
            st.session_state.session_id = uuid.uuid4().hex[:8]
            st.rerun()
        st.caption(f"Model: {agent_model()}  \nSession: {st.session_state.session_id}")

    page_header("Loan assistant", "Ask about live applications, applicants and portfolio totals, or about loan "
                "policy. The assistant looks things up before answering.")

    if not st.session_state.messages and "pending_question" not in st.session_state:
        with card("welcome"):
            empty_state("What would you like to know?",
                        "Pick a sample from the sidebar, or ask about an application by its ID.")

    for message in st.session_state.messages:
        avatar = ":material/person:" if message["role"] == "user" else ":material/account_balance:"
        with st.chat_message(message["role"], avatar=avatar):
            st.markdown(message["content"])
            _tool_steps(message.get("steps", []))

    question = st.chat_input("Ask about an application or loan policy…")
    pending = st.session_state.pop("pending_question", None)
    if question or pending:
        ask(question or pending)


main()
