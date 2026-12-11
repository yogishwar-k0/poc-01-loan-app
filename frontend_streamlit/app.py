"""Phase 1 secondary frontend (Streamlit, port 8501).

Run from the repo root:  streamlit run frontend_streamlit/app.py
Talks to the FastAPI backend at API_BASE_URL (default http://localhost:8000/api/v1).
"""
import os
from datetime import date, datetime

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

STATUSES = ["submitted", "under_review", "approved", "rejected", "disbursed"]
LOAN_TYPES = ["personal", "home", "auto"]
DOC_TYPES = ["id_proof", "income_proof", "bank_statement", "property_docs", "employment_letter"]
EMPLOYMENT = ["salaried", "self_employed", "unemployed"]
NEXT_STATUSES = {
    "submitted": ["under_review"],
    "under_review": ["approved", "rejected"],
    "approved": ["disbursed"],
    "rejected": [],
    "disbursed": [],
}
STATUS_COLORS = {
    "submitted": "blue",
    "under_review": "orange",
    "approved": "green",
    "rejected": "red",
    "disbursed": "violet",
}


def api_base() -> str:
    return os.getenv("API_BASE_URL", "http://localhost:8000/api/v1").rstrip("/")


def api(method: str, path: str, **kwargs) -> tuple[int, dict | list | None]:
    headers = kwargs.pop("headers", {})
    if st.session_state.get("token"):
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        response = requests.request(method, f"{api_base()}{path}", headers=headers, timeout=15, **kwargs)
    except requests.RequestException as exc:
        return 0, {"detail": f"Cannot reach the API at {api_base()}: {exc}"}
    try:
        body = response.json()
    except ValueError:
        body = None
    if response.status_code == 401 and st.session_state.get("token"):
        logout()
    return response.status_code, body


def error_text(body) -> str:
    detail = (body or {}).get("detail") if isinstance(body, dict) else None
    if isinstance(detail, list):
        return "; ".join(f"{'.'.join(str(p) for p in e.get('loc', [])[1:])}: {e.get('msg')}" for e in detail)
    return str(detail or "Unexpected error")


def fmt_inr(amount: float) -> str:
    return f"₹{amount:,.0f}"


def fmt_dt(value: str | None) -> str:
    if not value:
        return "-"
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone().strftime("%d %b %Y, %H:%M")


def badge(status: str) -> str:
    return f":{STATUS_COLORS.get(status, 'gray')}-background[{status.replace('_', ' ').title()}]"


def logout() -> None:
    for key in ("token", "user"):
        st.session_state.pop(key, None)


def open_application(application_id: int) -> None:
    # The sidebar radio owns the "nav" key, so it can't be changed after it renders;
    # stash the target and apply it at the top of the next run instead.
    st.session_state.selected_id = application_id
    st.session_state.pending_nav = "Application detail"
    st.rerun()


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------


def auth_view() -> None:
    st.title("Loan Application Management System")
    login_tab, register_tab = st.tabs(["Login", "Register"])

    with login_tab, st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Login", type="primary"):
            code, body = api("POST", "/auth/login", json={"email": email, "password": password})
            if code == 200:
                st.session_state.token = body["access_token"]
                st.session_state.user = body["user"]
                st.rerun()
            st.error(error_text(body))

    with register_tab, st.form("register"):
        name = st.text_input("Full name")
        email = st.text_input("Email", key="reg_email")
        password = st.text_input(
            "Password", type="password", key="reg_password",
            help="At least 8 characters, one uppercase letter and one digit.",
        )
        role = st.selectbox("Role", ["loan_officer", "manager", "applicant"])
        if st.form_submit_button("Create account", type="primary"):
            code, body = api(
                "POST", "/auth/register", json={"name": name, "email": email, "password": password, "role": role}
            )
            if code == 201:
                st.success("Account created — you can log in now.")
            else:
                st.error(error_text(body))


def list_view() -> None:
    st.header("Applications")
    c1, c2, c3, c4 = st.columns(4)
    status = c1.selectbox("Status", ["All", *STATUSES])
    loan_type = c2.selectbox("Loan type", ["All", *LOAN_TYPES])
    date_from = c3.date_input("From", value=None)
    date_to = c4.date_input("To", value=None)

    params = {"limit": 100}
    if status != "All":
        params["status"] = status
    if loan_type != "All":
        params["loan_type"] = loan_type
    if isinstance(date_from, date):
        params["date_from"] = date_from.isoformat()
    if isinstance(date_to, date):
        params["date_to"] = date_to.isoformat()

    code, body = api("GET", "/applications", params=params)
    if code != 200:
        st.error(error_text(body))
        return
    items = body["items"]
    st.caption(f"{body['total_count']} application(s)")
    if not items:
        st.info("No applications match these filters.")
        return

    header = st.columns([1, 3, 2, 2, 2, 3, 1])
    for col, label in zip(header, ["ID", "Applicant", "Loan type", "Amount", "Status", "Submitted", ""]):
        col.markdown(f"**{label}**")
    for item in items:
        row = st.columns([1, 3, 2, 2, 2, 3, 1])
        row[0].write(item["id"])
        row[1].write(item.get("applicant_name") or f"#{item['applicant_id']}")
        row[2].write(item["loan_type"].title())
        row[3].write(fmt_inr(item["amount_requested"]))
        row[4].markdown(badge(item["status"]))
        row[5].write(fmt_dt(item["submitted_at"]))
        if row[6].button("Open", key=f"open_{item['id']}"):
            open_application(item["id"])


def new_application_view() -> None:
    st.header("New application")

    with st.expander("Applicant not registered yet? Create one"):
        with st.form("new_applicant", clear_on_submit=True):
            c1, c2 = st.columns(2)
            name = c1.text_input("Name")
            email = c2.text_input("Email")
            phone = c1.text_input("Phone")
            credit_score = c2.number_input("Credit score (300-900, 0 = none)", 0, 900, 0)
            income = c1.number_input("Annual income (₹)", min_value=0.0, step=10000.0)
            employment = c2.selectbox("Employment status", EMPLOYMENT)
            if st.form_submit_button("Create applicant"):
                code, body = api("POST", "/applicants", json={
                    "name": name, "email": email, "phone": phone,
                    "credit_score": int(credit_score) or None,
                    "annual_income": income, "employment_status": employment,
                })
                if code == 201:
                    st.success(f"Applicant #{body['id']} created")
                else:
                    st.error(error_text(body))

    code, body = api("GET", "/applicants", params={"limit": 100})
    applicants = body["items"] if code == 200 else []
    if not applicants:
        st.info("Create an applicant first.")
        return
    labels = {f"#{a['id']} — {a['name']} ({a['email']})": a["id"] for a in applicants}

    with st.form("new_application"):
        applicant_label = st.selectbox("Applicant", list(labels))
        c1, c2 = st.columns(2)
        loan_type = c1.selectbox("Loan type", LOAN_TYPES)
        amount = c2.number_input("Amount requested (₹)", min_value=0.0, value=100000.0, step=10000.0)
        tenure = c1.number_input("Tenure (months)", min_value=0, value=12, step=6)
        purpose = st.text_area("Purpose", max_chars=500)
        if st.form_submit_button("Submit application", type="primary"):
            problems = []
            if not 10000 <= amount <= 10000000:
                problems.append("Amount must be between ₹10,000 and ₹1,00,00,000.")
            if not 6 <= tenure <= 360:
                problems.append("Tenure must be between 6 and 360 months.")
            if not purpose.strip():
                problems.append("Purpose is required.")
            if problems:
                for problem in problems:
                    st.error(problem)
                return
            code, body = api("POST", "/applications", json={
                "applicant_id": labels[applicant_label], "loan_type": loan_type,
                "amount_requested": amount, "tenure_months": int(tenure), "purpose": purpose.strip(),
            })
            if code == 201:
                open_application(body["id"])
            st.error(error_text(body))


def detail_view() -> None:
    st.header("Application detail")
    app_id = st.number_input("Application ID", min_value=1, step=1, value=st.session_state.get("selected_id", 1))
    st.session_state.selected_id = int(app_id)
    code, app = api("GET", f"/applications/{int(app_id)}")
    if code != 200:
        st.error(error_text(app))
        return

    st.subheader(f"Application #{app['id']}  {badge(app['status'])}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Loan type", app["loan_type"].title())
    c2.metric("Amount", fmt_inr(app["amount_requested"]))
    c3.metric("Tenure", f"{app['tenure_months']} months")
    c4.metric("Submitted", fmt_dt(app["submitted_at"]))
    st.write(f"**Purpose:** {app['purpose']}")

    applicant = app.get("applicant") or {}
    with st.expander("Applicant", expanded=True):
        st.write(
            f"**{applicant.get('name')}** · {applicant.get('email')} · {applicant.get('phone')}  \n"
            f"Employment: {applicant.get('employment_status', '').replace('_', ' ')} · "
            f"Annual income: {fmt_inr(applicant.get('annual_income') or 0)} · "
            f"Credit score: {applicant.get('credit_score') or 'N/A'}"
        )

    left, right = st.columns(2)
    with left:
        st.markdown("#### Status history")
        for entry in app["status_history"]:
            transition = (
                f"{entry['old_status']} → {entry['new_status']}" if entry["old_status"] else entry["new_status"]
            )
            st.markdown(f"- **{transition}** · {fmt_dt(entry['changed_at'])} · {entry['changed_by']}")
            if entry.get("remarks"):
                st.caption(f"  {entry['remarks']}")

        options = NEXT_STATUSES.get(app["status"], [])
        role = st.session_state.user["role"]
        if role == "applicant":
            st.info("Only loan officers and managers can update status.")
        elif options:
            with st.form("status_update"):
                new_status = st.selectbox("Move to", options)
                remarks = st.text_input("Remarks")
                if st.form_submit_button("Update status"):
                    code, body = api(
                        "PATCH", f"/applications/{app['id']}/status",
                        json={"new_status": new_status, "remarks": remarks or None},
                    )
                    if code == 200:
                        st.rerun()
                    st.error(error_text(body))
        else:
            st.caption("This application is in a final state.")

    with right:
        st.markdown("#### Documents")
        if app["documents"]:
            for doc in app["documents"]:
                d1, d2 = st.columns([4, 1])
                d1.write(
                    f"{'✅' if doc['verified'] else '⏳'} **{doc['doc_type']}** — {doc['file_name']} "
                    f"({fmt_dt(doc['uploaded_at'])})"
                )
                if not doc["verified"] and st.session_state.user["role"] != "applicant":
                    if d2.button("Verify", key=f"verify_{doc['id']}"):
                        api("PATCH", f"/applications/{app['id']}/documents/{doc['id']}/verify")
                        st.rerun()
        else:
            st.caption("No documents uploaded.")
        with st.form("upload_document", clear_on_submit=True):
            doc_type = st.selectbox("Document type", DOC_TYPES)
            file_name = st.text_input("File name", placeholder="aadhaar.pdf")
            if st.form_submit_button("Add document"):
                code, body = api(
                    "POST", f"/applications/{app['id']}/documents",
                    json={"doc_type": doc_type, "file_name": file_name},
                )
                if code == 201:
                    st.rerun()
                st.error(error_text(body))


def dashboard_view() -> None:
    st.header("Dashboard")
    code, body = api("GET", "/dashboard/summary")
    if code != 200:
        st.error(error_text(body))
        return
    c1, c2 = st.columns(2)
    c1.metric("Total applications", body["total_applications"])
    c2.metric("Total amount requested", fmt_inr(body["total_amount_requested"]))

    st.markdown("#### By status")
    cols = st.columns(len(STATUSES))
    for col, status in zip(cols, STATUSES):
        col.metric(status.replace("_", " ").title(), body["by_status"].get(status, 0))

    st.markdown("#### By loan type")
    cols = st.columns(len(LOAN_TYPES))
    for col, loan_type in zip(cols, LOAN_TYPES):
        col.metric(loan_type.title(), body["by_loan_type"].get(loan_type, 0))


VIEWS = {
    "Applications": list_view,
    "New application": new_application_view,
    "Application detail": detail_view,
    "Dashboard": dashboard_view,
}


def main() -> None:
    st.set_page_config(page_title="Loan Management", page_icon="🏦", layout="wide")
    if not st.session_state.get("token"):
        auth_view()
        return

    if "pending_nav" in st.session_state:
        st.session_state.nav = st.session_state.pop("pending_nav")

    user = st.session_state.user
    with st.sidebar:
        st.markdown(f"**{user['name']}**  \n{user['email']}  \nRole: `{user['role']}`")
        st.radio("Navigate", list(VIEWS), key="nav")
        if st.button("Log out"):
            logout()
            st.rerun()
    VIEWS[st.session_state.nav]()


main()
