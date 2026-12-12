"""Underwriting runner: a command-line tool and a Streamlit page (AGENTS.md section 8).

  python -m multi_agent.main 5            print the recommendation for application 5
  python -m multi_agent.main 5 --json     the full final state as JSON
  streamlit run multi_agent/main.py       the same pipeline as a page (look and feel from ui_kit, section 12)

Both need the Phase 1 API (API_BASE_URL) and a token (API_JWT_TOKEN, or sign in on the page). The pipeline only
recommends: it never changes an application's status.
"""
import argparse
import json
import sys
from pathlib import Path

# `streamlit run` puts only this script's folder on sys.path; `multi_agent`, `agent` and `ui_kit` live at the repo root.
_ROOT = str(Path(__file__).resolve().parents[1])
if _ROOT not in sys.path:  # reruns re-execute this file; do not grow sys.path
    sys.path.insert(0, _ROOT)

import multi_agent  # noqa: E402,F401
from multi_agent.agents.compliance_checker import REQUIRED_DOCS  # noqa: E402
from multi_agent.graph import evaluate_loan_application  # noqa: E402
from multi_agent.state import LoanProcessingState  # noqa: E402

AGENT_LABELS = {
    "data_collector": "Data collector",
    "risk_assessor": "Risk assessor",
    "compliance_checker": "Compliance checker",
    "decision_maker": "Decision maker",
}
DECISION_LABELS = {
    "APPROVE": "Recommend approval",
    "REJECT": "Recommend rejection",
    "REQUEST_MORE_INFO": "More information needed",
}


def format_report(state: LoanProcessingState) -> str:
    """A plain-text report of one underwriting run."""
    lines = [f"Application {state['application_id']}"]
    for entry in state["messages"]:
        lines.append(f"  [{AGENT_LABELS.get(entry['agent'], entry['agent'])}] {entry['message']}")
    if state["errors"]:
        lines += ["", "Stopped: " + "; ".join(state["errors"])]
        return "\n".join(lines)
    risk, compliance = state["risk_assessment"], state["compliance_check"]
    lines += [
        "",
        f"Risk score: {risk['overall_risk_score']:.0f}/100 (credit {risk['credit_risk_level']}, "
        f"employment {risk['employment_risk']}, EMI ₹{risk['emi_amount']:,.0f}, "
        f"affordable: {risk['emi_affordability']})",
        f"Compliance: {'passed' if compliance['compliance_passed'] else 'failed'}"
        + (f" (missing: {', '.join(compliance['missing_documents'])})" if compliance["missing_documents"] else ""),
        "",
        f"Decision: {DECISION_LABELS.get(state['final_decision'], state['final_decision'])} ({state['final_decision']})",
        state["reasoning"],
    ]
    return "\n".join(lines)


def cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a loan application through the underwriting agents.")
    parser.add_argument("application_id", help="ID of the application to evaluate")
    parser.add_argument("--json", action="store_true", help="print the full final state as JSON")
    args = parser.parse_args(argv)
    # Redirected output on Windows defaults to a legacy codepage that cannot encode the rupee sign.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    state = evaluate_loan_application(args.application_id)
    print(json.dumps(state, indent=2, default=str, ensure_ascii=False) if args.json else format_report(state))
    return 1 if state["errors"] else 0


# --------------------------------------------------------------------------- Streamlit page


def run_ui() -> None:
    import streamlit as st

    from agent.config import api_base, api_token
    from agent.tools import _call_api
    from agent.ui_shared import render_api_status
    from ui_kit import (LOGO, LOGO_MARK, apply_theme, card, card_title, details_list, doc_row, empty_state,
                        fmt_inr, label, page_header, render, tag)

    @st.cache_data(ttl=15, show_spinner=False)
    def application_options(base: str, token: str) -> dict[str, str]:
        data = _call_api("GET", "/applications", params={"limit": 100})
        if "error" in data:
            return {}
        return {
            f"#{a['id']} · {a.get('applicant_name') or 'Applicant ' + str(a['applicant_id'])} · "
            f"{label(a['loan_type'])} · {fmt_inr(a['amount_requested'])} · {label(a['status'])}": str(a["id"])
            for a in data["items"]
        }

    def decision_card(state: LoanProcessingState) -> None:
        decision = state["final_decision"]
        name = (state["applicant_data"] or {}).get("name", "")
        with card("decision"):
            card_title("Recommendation", f"Application #{state['application_id']}" + (f" · {name}" if name else ""))
            render(f'<div style="margin:2px 0 10px">{tag(DECISION_LABELS.get(decision, decision), ok=decision == "APPROVE")}</div>')
            st.write(state["reasoning"])
            st.caption("This is a recommendation only. The application's status has not been changed.")

    def risk_card(risk: dict) -> None:
        with card("risk", height="stretch"):
            card_title("Risk assessment", "Rule-based metrics, summarised by the model")
            details_list([
                ("Risk score", f"{risk['overall_risk_score']:.0f} / 100 (higher is safer)"),
                ("Credit risk", label(risk["credit_risk_level"])),
                ("Employment risk", label(risk["employment_risk"])),
                ("Estimated EMI", f"{fmt_inr(risk['emi_amount'])} per month at 12%"),
                ("Debt-to-income", f"{risk['debt_to_income_ratio']:.0%}"),
                ("EMI affordable", "Yes" if risk["emi_affordability"] == "yes" else "No"),
            ])
            st.write(risk["risk_summary"])

    def compliance_card(state: LoanProcessingState) -> None:
        check = state["compliance_check"]
        loan_type = state["application_data"].get("loan_type", "")
        uploaded = {d["doc_type"]: d for d in state["documents"]}
        rows = []
        for doc_type in REQUIRED_DOCS.get(loan_type, []):
            if doc_type in uploaded:
                sub = "On file · verified" if uploaded[doc_type].get("verified") else "On file · not yet verified"
                rows.append(doc_row(label(doc_type), sub))
            else:
                rows.append(doc_row(label(doc_type), "Required, not yet received", missing=True))
        with card("compliance", height="stretch"):
            card_title("Compliance", f"{label(loan_type)} loan checklist")
            render("".join(rows))
            details_list([
                ("Result", "Passed" if check["compliance_passed"] else "Not passed"),
                ("KYC verified", "Yes" if check["kyc_verified"] else "No"),
                ("Within loan limit", "Yes" if check["amount_within_limit"] else "No"),
            ])

    def trace_card(state: LoanProcessingState) -> None:
        with st.expander("Agent trace", icon=":material/account_tree:"):
            for entry in state["messages"]:
                st.markdown(f"**{AGENT_LABELS.get(entry['agent'], entry['agent'])}** · {entry['message']}")

    st.set_page_config(page_title="LAMS · Underwriting", page_icon=LOGO_MARK, layout="wide")
    apply_theme()
    st.logo(LOGO, icon_image=LOGO_MARK, size="large")

    with st.sidebar:
        render_api_status()
        st.caption("Four agents review the application in order: data collector, risk assessor, compliance "
                   "checker, decision maker. The result is a recommendation; nothing is changed in the system.")

    page_header("Underwriting", "Evaluate a loan application with the four underwriting agents.")

    options = application_options(api_base(), api_token())
    with card("picker"):
        if options:
            choice = st.selectbox("Application", list(options), label_visibility="collapsed")
            application_id = options[choice]
        else:
            application_id = str(st.number_input("Application ID", min_value=1, step=1, value=1))
            st.caption("Applications could not be listed; enter an ID directly.")
        run = st.button("Evaluate application", type="primary", icon=":material/play_arrow:")

    if run:
        with st.spinner("The agents are reviewing the application…"):
            st.session_state.underwriting = evaluate_loan_application(application_id)

    state = st.session_state.get("underwriting")
    if state is None:
        with card("empty"):
            empty_state("No evaluation yet", "Choose an application and run the evaluation to see the recommendation.")
        return
    if state["errors"]:
        st.error(" ".join(state["errors"]), icon=":material/error:")
        trace_card(state)
        return

    decision_card(state)
    left, right = st.columns(2)
    with left:
        risk_card(state["risk_assessment"])
    with right:
        compliance_card(state)
    trace_card(state)


def _running_in_streamlit() -> bool:
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        return get_script_run_ctx(suppress_warning=True) is not None
    except Exception:  # noqa: BLE001
        return False


if __name__ == "__main__":
    if _running_in_streamlit():
        run_ui()
    else:
        sys.exit(cli())
