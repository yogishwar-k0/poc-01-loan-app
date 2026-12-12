"""Phase 1 secondary frontend (Streamlit, port 8501).

Run from the repo root:  streamlit run frontend_streamlit/app.py
Talks to the FastAPI backend at API_BASE_URL (default http://localhost:8000/api/v1).
Look and feel come from the shared ui_kit package (see AGENTS.md section 12).
"""
import os
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

# `streamlit run` puts only this script's folder on sys.path; `ui_kit` and `backend/` live under the repo root.
_ROOT = Path(__file__).resolve().parents[1]
for _path in (str(_ROOT), str(_ROOT / "backend")):
    if _path not in sys.path:  # reruns re-execute this file; do not grow sys.path
        sys.path.insert(0, _path)

from app.config import load_environment  # noqa: E402
from ui_kit import (  # noqa: E402
    LOAN_TYPES, LOGO, LOGO_MARK, STATUS_COLORS, STATUSES, amount_in_words, apply_theme, badge, card, card_title,
    details_list, doc_row, empty_state, esc, fmt_inr, fmt_inr_compact, fmt_tenure, icon, label, loan_type_bars,
    page_header, progress_steps, render, status_distribution, tag, timeline, user_block,
)

load_environment()

DOC_TYPES = ["id_proof", "income_proof", "bank_statement", "property_docs", "employment_letter"]
EMPLOYMENT = ["salaried", "self_employed", "unemployed"]
NEXT_STATUSES = {
    "submitted": ["under_review"],
    "under_review": ["approved", "rejected"],
    "approved": ["disbursed"],
    "rejected": [],
    "disbursed": [],
}
# Mandatory documents per loan type (user manual section 4; mirrors the Phase 5 compliance checker).
REQUIRED_DOCS = {
    "personal": ["id_proof", "income_proof", "bank_statement"],
    "home": ["id_proof", "income_proof", "bank_statement", "property_docs", "employment_letter"],
    "auto": ["id_proof", "income_proof", "bank_statement"],
}
LOAN_TYPE_HINTS = {
    "personal": "Unsecured, up to 60 months",
    "home": "Property-backed, up to 30 years",
    "auto": "Vehicle finance, up to 84 months",
}

# Page objects registered with st.navigation on this run (needed by st.switch_page).
PAGES: dict = {}


def api_base() -> str:
    return (os.getenv("API_BASE_URL") or "http://127.0.0.1:8000/api/v1").rstrip("/")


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


def _local(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()


def fmt_dt(value: str | None) -> str:
    return _local(value).strftime("%d %b %Y, %H:%M") if value else "—"


def fmt_day(value: str | None) -> str:
    return _local(value).strftime("%d %b %Y") if value else "—"


def logout() -> None:
    for key in ("token", "user"):
        st.session_state.pop(key, None)


def open_application(application_id: int) -> None:
    st.session_state.selected_id = int(application_id)
    st.switch_page(PAGES["detail"])


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

_HIGHLIGHTS = [
    ("file", "Every application in one place", "Personal, home and auto loans, from submission to disbursement."),
    ("under_review", "A complete audit trail", "Each status change is recorded with who made it, when and why."),
    ("shield", "Role-based access", "Officers review, managers disburse. Applicants see only their own data."),
]


def auth_view() -> None:
    aside, _, main = st.columns([5, 1, 5], vertical_alignment="center")
    with aside:
        items = "".join(
            f"<li>{icon(name, 18, 1.75, '#ffffff')}<div><strong>{title}</strong>{text}</div></li>" for name, title, text in _HIGHLIGHTS
        )
        render(
            '<div class="lams-auth-aside"><div class="lams-brand"><img src="data:image/svg+xml;utf8,'
            "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 28 28'%3E%3Crect width='28' height='28' rx='7' "
            "fill='white'/%3E%3Cpath d='M8 19.5h12M8 15h8M8 10.5h12' stroke='%2316181d' stroke-width='2' "
            "stroke-linecap='round'/%3E%3C/svg%3E\" width=\"30\" height=\"30\" alt=\"\">"
            '<div style="color:#fff">LAMS<small>Loan applications</small></div></div>'
            f"<h2>Lending operations, kept calm and accountable.</h2><ul>{items}</ul></div>"
        )
    with main:
        page_header("Welcome", "Sign in with your work email, or create an account.")
        login_tab, register_tab = st.tabs(["Sign in", "Register"])

        with login_tab, st.form("login", border=False):
            email = st.text_input("Email", placeholder="name@bank.com")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in", type="primary", width="stretch"):
                code, body = api("POST", "/auth/login", json={"email": email, "password": password})
                if code == 200:
                    st.session_state.token = body["access_token"]
                    st.session_state.user = body["user"]
                    st.rerun()
                st.error(error_text(body), icon=":material/error:")

        with register_tab, st.form("register", border=False):
            name = st.text_input("Full name")
            email = st.text_input("Email", key="reg_email", placeholder="name@bank.com")
            password = st.text_input(
                "Password", type="password", key="reg_password",
                help="At least 8 characters, one uppercase letter and one digit.",
            )
            role = st.selectbox(
                "Role", ["loan_officer", "manager", "applicant"],
                format_func=lambda r: {"manager": "Branch manager"}.get(r, label(r)),
            )
            if st.form_submit_button("Create account", type="primary", width="stretch"):
                code, body = api(
                    "POST", "/auth/register", json={"name": name, "email": email, "password": password, "role": role}
                )
                if code == 201:
                    st.success("Account created. Sign in to continue.", icon=":material/check_circle:")
                else:
                    st.error(error_text(body), icon=":material/error:")


def dashboard_view() -> None:
    head, action = st.columns([5, 1], vertical_alignment="bottom")
    with head:
        page_header("Overview", "Portfolio health across every application.")
    with action:
        if st.button("Refresh", icon=":material/refresh:", width="stretch"):
            st.rerun()

    code, body = api("GET", "/dashboard/summary")
    if code != 200:
        st.error(error_text(body), icon=":material/error:")
        return
    total = body["total_applications"]
    s = body["by_status"]
    decided = s.get("approved", 0) + s.get("disbursed", 0) + s.get("rejected", 0)
    approved = s.get("approved", 0) + s.get("disbursed", 0)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total applications", f"{total:,}", "All statuses", delta_color="off", delta_arrow="off", border=True)
    c2.metric("Amount requested", fmt_inr_compact(body["total_amount_requested"]),
              fmt_inr(body["total_amount_requested"]), delta_color="off", delta_arrow="off", border=True)
    c3.metric("Awaiting decision", s.get("submitted", 0) + s.get("under_review", 0),
              f"{s.get('submitted', 0)} submitted · {s.get('under_review', 0)} in review",
              delta_color="off", delta_arrow="off", border=True)
    c4.metric("Approval rate", f"{round(approved / decided * 100)}%" if decided else "—",
              f"{approved} of {decided} decided" if decided else "No decisions yet",
              delta_color="off", delta_arrow="off", border=True)

    if total == 0:
        with card("empty-overview"):
            empty_state("Nothing to report yet", "Metrics appear once the first application is submitted.")
        return

    left, right = st.columns(2)
    with left, card("status", height="stretch"):
        card_title("Status distribution", f"Share of all {total} applications")
        status_distribution(s, total)
    with right, card("loan-types", height="stretch"):
        card_title("Applications by loan type", "Count of applications per product")
        loan_type_bars(body["by_loan_type"], total)


def _status_style(value: str) -> str:
    key = value.lower().replace(" ", "_")
    if key not in STATUS_COLORS:
        return ""
    _, text, bg = STATUS_COLORS[key]
    return f"color: {text}; background-color: {bg}; font-weight: 550"


def list_view() -> None:
    head, action = st.columns([5, 1], vertical_alignment="bottom")
    with head:
        page_header("Applications", "Review, filter and open any loan application.")
    with action:
        if st.button("New application", icon=":material/add:", type="primary", width="stretch"):
            st.switch_page(PAGES["new"])

    _, summary = api("GET", "/dashboard/summary")
    counts = summary if isinstance(summary, dict) and "by_status" in summary else None

    def tab_label(value: str) -> str:
        if value == "all":
            return f"All · {counts['total_applications']}" if counts else "All"
        return f"{label(value)} · {counts['by_status'].get(value, 0)}" if counts else label(value)

    status = st.segmented_control(
        "Status", ["all", *STATUSES], default="all", format_func=tab_label, label_visibility="collapsed", key="f_status",
    ) or "all"

    c1, c2, c3, _ = st.columns([2, 2, 2, 3])
    loan_type = c1.selectbox("Loan type", ["all", *LOAN_TYPES],
                             format_func=lambda t: "All loan types" if t == "all" else f"{label(t)} loan")
    date_from = c2.date_input("Submitted from", value=None, format="DD/MM/YYYY")
    date_to = c3.date_input("Submitted to", value=None, format="DD/MM/YYYY")

    params = {"limit": 100}
    if status != "all":
        params["status"] = status
    if loan_type != "all":
        params["loan_type"] = loan_type
    if isinstance(date_from, date):
        params["date_from"] = date_from.isoformat()
    if isinstance(date_to, date):
        params["date_to"] = date_to.isoformat()

    code, body = api("GET", "/applications", params=params)
    if code != 200:
        st.error(error_text(body), icon=":material/error:")
        return
    items = body["items"]
    if not items:
        with card("empty-list"):
            if len(params) > 1:
                empty_state("No applications match these filters", "Try another status, loan type or date range.")
            else:
                empty_state("No applications yet", "New applications start in Submitted and appear here.")
        return

    frame = pd.DataFrame([{
        "ID": item["id"],
        "Applicant": item.get("applicant_name") or f"Applicant #{item['applicant_id']}",
        "Purpose": item["purpose"],
        "Loan": label(item["loan_type"]),
        "Amount": item["amount_requested"],
        "Tenure": fmt_tenure(item["tenure_months"]),
        "Status": label(item["status"]),
        "Submitted": fmt_day(item["submitted_at"]),
    } for item in items])
    styled = frame.style.format({"Amount": fmt_inr}).map(_status_style, subset=["Status"])

    event = st.dataframe(
        styled, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row", key="app_table",
        column_config={
            "ID": st.column_config.NumberColumn("ID", format="#%d", width="small"),
            "Purpose": st.column_config.TextColumn(width="medium"),
            "Amount": st.column_config.NumberColumn("Amount", width="small"),
        },
    )
    st.caption(f"{body['total_count']} application(s). Select a row to open it.")
    if event.selection.rows:
        open_application(frame.iloc[event.selection.rows[0]]["ID"])


@st.dialog("New applicant")
def new_applicant_dialog() -> None:
    st.caption("They will be selected for this application once saved.")
    with st.form("new_applicant", border=False):
        c1, c2 = st.columns(2)
        name = c1.text_input("Full name")
        email = c2.text_input("Email")
        phone = c1.text_input("Phone")
        employment = c2.selectbox("Employment", EMPLOYMENT, format_func=label)
        income = c1.number_input("Annual income (₹)", min_value=0.0, step=10000.0, value=None)
        credit_score = c2.number_input("Credit score (optional)", min_value=300, max_value=900, value=None)
        if st.form_submit_button("Save applicant", type="primary", width="stretch"):
            code, body = api("POST", "/applicants", json={
                "name": name, "email": email, "phone": phone,
                "credit_score": int(credit_score) if credit_score else None,
                "annual_income": income or 0, "employment_status": employment,
            })
            if code == 201:
                st.session_state.pending_applicant = body["id"]
                st.rerun()
            st.error(error_text(body), icon=":material/error:")


def new_application_view() -> None:
    if st.button("Applications", icon=":material/arrow_back:", type="tertiary"):
        st.switch_page(PAGES["list"])
    page_header("New application", "Capture the loan request. It enters the pipeline as Submitted.")

    code, body = api("GET", "/applicants", params={"limit": 100})
    applicants = {a["id"]: a for a in body["items"]} if code == 200 else {}
    if "pending_applicant" in st.session_state:
        st.session_state.na_applicant = st.session_state.pop("pending_applicant")

    form_col, summary_col = st.columns([2, 1], gap="medium")
    with form_col, card("new-form"):
        card_title("Applicant", "Who is borrowing.")
        a1, a2 = st.columns([4, 1], vertical_alignment="bottom")
        applicant_id = a1.selectbox(
            "Applicant", list(applicants), index=None, placeholder="Select an applicant…", key="na_applicant",
            format_func=lambda i: f"{applicants[i]['name']} · {applicants[i]['email']}",
        )
        if a2.button("New", icon=":material/person_add:", width="stretch"):
            new_applicant_dialog()

        st.divider()
        card_title("Loan", "Product, amount and repayment term.")
        loan_type = st.segmented_control(
            "Loan type", LOAN_TYPES, default="personal", format_func=lambda t: f"{label(t)} loan", key="na_type",
        ) or "personal"
        st.caption(LOAN_TYPE_HINTS[loan_type])
        l1, l2 = st.columns(2)
        amount = l1.number_input("Amount requested (₹)", min_value=0.0, step=10000.0, value=None,
                                 placeholder="10,000 to 1,00,00,000")
        tenure = l2.number_input("Tenure (months)", min_value=0, step=6, value=None, placeholder="6 to 360")
        if amount:
            l1.caption(f"{fmt_inr(amount)} · {amount_in_words(amount)}")
        if tenure:
            l2.caption(fmt_tenure(tenure))

        st.divider()
        card_title("Purpose", "A short note for the reviewing officer.")
        purpose = st.text_area("Purpose", max_chars=500, label_visibility="collapsed",
                               placeholder="e.g. Renovation of a family home")

        if st.button("Submit application", type="primary"):
            problems = []
            if applicant_id is None:
                problems.append("Select an applicant.")
            if not amount or not 10000 <= amount <= 10000000:
                problems.append("Amount must be between ₹10,000 and ₹1,00,00,000.")
            if not tenure or not 6 <= tenure <= 360:
                problems.append("Tenure must be a whole number of months between 6 and 360.")
            if not purpose.strip():
                problems.append("Purpose is required.")
            if problems:
                st.error("  \n".join(problems), icon=":material/error:")
            else:
                code, created = api("POST", "/applications", json={
                    "applicant_id": applicant_id, "loan_type": loan_type,
                    "amount_requested": amount, "tenure_months": int(tenure), "purpose": purpose.strip(),
                })
                if code == 201:
                    open_application(created["id"])
                st.error(error_text(created), icon=":material/error:")

    with summary_col, card("new-summary"):
        docs = "".join(f"<li style='margin:6px 0'>{label(d)}</li>" for d in REQUIRED_DOCS[loan_type])
        who = applicants[applicant_id]["name"] if applicant_id in applicants else "—"
        render(
            '<div class="lams-label">Summary</div>'
            f'<div class="lams-hero" style="font-size:1.6rem{";color:var(--muted)" if not amount else ""}">'
            f"{fmt_inr(amount) if amount else '₹0'}</div>"
            f'<div class="lams-muted">{label(loan_type)} loan{" · " + fmt_tenure(tenure) if tenure else ""}</div>'
            f'<dl class="lams-dl" style="grid-template-columns:auto 1fr;margin:20px 0">'
            f"<dt>Applicant</dt><dd style='text-align:right'>{esc(who)}</dd>"
            f"<dt>Initial status</dt><dd style='text-align:right'>{badge('submitted')}</dd></dl>"
            f'<div class="lams-label">Documents to collect</div>'
            f'<ul style="padding-left:18px;margin:8px 0 0;color:var(--text-2)">{docs}</ul>'
        )


def _documents_card(app: dict, role: str) -> None:
    required = REQUIRED_DOCS.get(app["loan_type"], [])
    docs = app["documents"]
    received = sum(1 for t in required if any(d["doc_type"] == t for d in docs))

    with card("documents"):
        h1, h2 = st.columns([3, 1], vertical_alignment="center")
        with h1:
            card_title("Documents", f"{label(app['loan_type'])} loan checklist")
        with h2:
            render(f'<div class="lams-small lams-muted" style="text-align:right">{received}/{len(required)} received</div>'
                   f'<div class="lams-meter"><span style="width:{received / len(required) * 100 if required else 0}%"></span></div>')

        rows = []
        for t in required:
            of_type = [d for d in docs if d["doc_type"] == t]
            rows.extend(of_type or [{"missing": True, "doc_type": t}])
        rows.extend(d for d in docs if d["doc_type"] not in required)

        for doc in rows:
            left, right = st.columns([5, 1.3], vertical_alignment="center")
            with left:
                if doc.get("missing"):
                    render(doc_row(label(doc["doc_type"]), "Required, not yet received", missing=True))
                else:
                    render(doc_row(doc["file_name"], f"{label(doc['doc_type'])} · {fmt_dt(doc['uploaded_at'])}"))
            with right:
                if doc.get("missing"):
                    render(f'<div style="text-align:right">{tag("Missing")}</div>')
                elif doc["verified"]:
                    render(f'<div style="text-align:right">{tag("Verified", ok=True)}</div>')
                elif role != "applicant":
                    if st.button("Verify", key=f"verify_{doc['id']}", width="stretch"):
                        code, body = api("PATCH", f"/applications/{app['id']}/documents/{doc['id']}/verify")
                        if code == 200:
                            st.rerun()
                        st.error(error_text(body), icon=":material/error:")
                else:
                    render(f'<div style="text-align:right">{tag("Pending review")}</div>')

        missing = [t for t in required if not any(d["doc_type"] == t for d in docs)]
        with st.form("upload_document", clear_on_submit=True, border=False):
            f1, f2, f3 = st.columns([2, 3, 1], vertical_alignment="bottom")
            doc_type = f1.selectbox("Document type", DOC_TYPES, format_func=label,
                                    index=DOC_TYPES.index(missing[0]) if missing else 0)
            file_name = f2.text_input("File name", placeholder="aadhaar.pdf")
            if f3.form_submit_button("Add", icon=":material/add:", width="stretch"):
                code, body = api("POST", f"/applications/{app['id']}/documents",
                                 json={"doc_type": doc_type, "file_name": file_name})
                if code == 201:
                    st.rerun()
                st.error(error_text(body), icon=":material/error:")


def _status_card(app: dict, role: str) -> None:
    with card("next-step"):
        card_title("Next step")
        options = NEXT_STATUSES.get(app["status"], [])
        if role == "applicant":
            st.caption(":material/lock: Only loan officers and managers can update status.")
            return
        if not options:
            st.caption(":material/lock: This application is in a final state. No further transitions.")
            return
        new_status = st.segmented_control(
            "Move to", options, default=options[0], format_func=label, key=f"next_{app['id']}_{app['status']}",
            width="stretch",
        ) or options[0]
        remarks = st.text_area(
            "Remarks", key=f"remarks_{app['id']}_{app['status']}",
            placeholder="Reason for rejection (required)" if new_status == "rejected" else "Remarks for the audit trail (optional)",
        )
        if new_status == "disbursed" and role != "manager":
            st.warning("Only a branch manager can disburse an approved application.", icon=":material/info:")
        if st.button(f"Move to {label(new_status).lower()}", type="primary", width="stretch"):
            if new_status == "rejected" and not remarks.strip():
                st.error("Add a reason when rejecting an application.", icon=":material/error:")
                return
            code, body = api("PATCH", f"/applications/{app['id']}/status",
                             json={"new_status": new_status, "remarks": remarks or None})
            if code == 200:
                st.rerun()
            st.error(error_text(body), icon=":material/error:")


def detail_view() -> None:
    back, _, picker = st.columns([2, 4, 1.4], vertical_alignment="bottom")
    if back.button("Applications", icon=":material/arrow_back:", type="tertiary"):
        st.switch_page(PAGES["list"])
    app_id = picker.number_input("Application #", min_value=1, step=1, value=st.session_state.get("selected_id", 1))
    st.session_state.selected_id = int(app_id)

    code, app = api("GET", f"/applications/{int(app_id)}")
    if code != 200:
        with card("not-found"):
            empty_state("Application not found", error_text(app))
        return

    role = st.session_state.user["role"]
    applicant = app.get("applicant") or {}
    page_header(
        applicant.get("name") or f"Applicant #{app['applicant_id']}",
        f"{label(app['loan_type'])} loan · submitted {fmt_day(app['submitted_at'])}",
        eyebrow=f"Application #{app['id']}",
        title_suffix=badge(app["status"]),
        aside=(f'<div class="lams-label">Amount requested</div><div class="lams-hero">{fmt_inr(app["amount_requested"])}</div>'
               f'<div class="lams-small lams-muted">{amount_in_words(app["amount_requested"])} over '
               f'{fmt_tenure(app["tenure_months"])}</div>'),
    )
    with card("progress"):
        progress_steps(app["status"], app["status_history"], fmt_day)

    left, right = st.columns([3, 2], gap="medium")
    with left:
        with card("loan"):
            card_title("Loan")
            details_list([
                ("Loan type", label(app["loan_type"])),
                ("Amount", fmt_inr(app["amount_requested"])),
                ("Tenure", f"{app['tenure_months']} months ({fmt_tenure(app['tenure_months'])})"),
                ("Purpose", app["purpose"]),
                ("Last updated", fmt_dt(app.get("updated_at"))),
            ])
        with card("applicant"):
            card_title("Applicant")
            if applicant:
                details_list([
                    ("Name", applicant.get("name")),
                    ("Email", applicant.get("email")),
                    ("Phone", applicant.get("phone")),
                    ("Employment", label(applicant.get("employment_status"))),
                    ("Annual income", fmt_inr(applicant.get("annual_income"))),
                    ("Credit score", applicant.get("credit_score") or "Not available"),
                ])
            else:
                st.caption("Applicant details unavailable.")
        _documents_card(app, role)
    with right:
        _status_card(app, role)
        with card("activity"):
            card_title("Activity")
            timeline(app["status_history"], fmt_dt)


def main() -> None:
    st.set_page_config(page_title="LAMS · Loan applications", page_icon=LOGO_MARK, layout="wide")
    apply_theme()
    if not st.session_state.get("token"):
        auth_view()
        return

    PAGES.update({
        "dashboard": st.Page(dashboard_view, title="Overview", icon=":material/space_dashboard:", url_path="overview"),
        "list": st.Page(list_view, title="Applications", icon=":material/folder_open:", url_path="applications",
                        default=True),
        "new": st.Page(new_application_view, title="New application", icon=":material/note_add:", url_path="new"),
        "detail": st.Page(detail_view, title="Application detail", icon=":material/description:",
                          url_path="application"),
    })
    nav = st.navigation(list(PAGES.values()))
    st.logo(LOGO, icon_image=LOGO_MARK, size="large")

    user = st.session_state.user
    with st.sidebar:
        st.space("large")
        user_block(user["name"], user["role"])
        if st.button("Log out", icon=":material/logout:", type="tertiary"):
            logout()
            st.rerun()
    nav.run()


def _running_in_streamlit() -> bool:
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        return get_script_run_ctx(suppress_warning=True) is not None
    except Exception:  # noqa: BLE001
        return False


if _running_in_streamlit():  # importing this module (tests, tooling) must not render the page
    main()
