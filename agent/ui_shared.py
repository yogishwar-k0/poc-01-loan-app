"""Streamlit pieces shared by the agent UIs (Phases 3 and 4): API connection status and inline sign-in."""
import os

import requests
import streamlit as st

from agent.config import api_base, api_token


def api_root() -> str:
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


def sign_in_form(form_key: str = "api-sign-in") -> None:
    with st.form(form_key):
        st.caption("Sign in to the loan API so the assistant can read and update live applications.")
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


def render_api_status() -> None:
    """Sidebar block: connected / offline (with the start command) / signed-out (with the form)."""
    status = connection_status(api_base(), api_token())
    if status == "ok":
        st.success("Connected to the loan API", icon=":material/check_circle:")
    elif status == "offline":
        st.error(f"Loan API offline at {api_root()}. Start it with "
                 "`uvicorn app.main:app --app-dir backend --port 8000`.", icon=":material/cloud_off:")
    else:
        st.warning("Not signed in to the loan API.", icon=":material/lock:")
        sign_in_form()
