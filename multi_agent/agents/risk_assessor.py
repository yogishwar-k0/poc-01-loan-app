"""Agent 2: deterministic risk metrics, with a short Gemini-written summary (template fallback)."""
import multi_agent  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from app.utils.finance import calculate_emi
from langsmith import traceable
from multi_agent.common import activation, update, write_text
from multi_agent.state import LoanProcessingState, RiskAssessment

ASSUMED_ANNUAL_RATE = 12.0  # % p.a., used to size the EMI for every loan type
EXISTING_OBLIGATIONS_SHARE = 0.10  # of monthly income, assumed as other EMIs
EMI_INCOME_LIMIT = 0.50  # EMI must stay under this share of monthly income


def credit_risk_level(credit_score: int | None) -> str:
    if credit_score is None or credit_score < 650:
        return "high"
    return "low" if credit_score >= 750 else "medium"


def employment_risk_level(employment_status: str | None) -> str:
    return {"salaried": "low", "self_employed": "medium"}.get(str(employment_status), "high")


def compute_risk(application: dict, applicant: dict) -> RiskAssessment:
    """The deterministic baseline of AGENTS.md section 8.2. Nothing here depends on an LLM."""
    amount = float(application.get("amount_requested") or 0)
    tenure = int(application.get("tenure_months") or 0)
    emi = calculate_emi(amount, ASSUMED_ANNUAL_RATE, tenure) if tenure > 0 else 0.0
    monthly_income = float(applicant.get("annual_income") or 0) / 12.0
    obligations = EXISTING_OBLIGATIONS_SHARE * monthly_income
    dti = round((obligations + emi) / monthly_income, 4) if monthly_income > 0 else 1.0
    affordable = "yes" if monthly_income > 0 and emi < EMI_INCOME_LIMIT * monthly_income else "no"
    credit = credit_risk_level(applicant.get("credit_score"))
    employment = employment_risk_level(applicant.get("employment_status"))

    score = 100.0
    score -= {"high": 30, "medium": 10}.get(credit, 0)
    score -= 20 if affordable == "no" else 0
    score -= {"high": 15, "medium": 10}.get(employment, 0)
    return {
        "debt_to_income_ratio": dti,
        "emi_amount": emi,
        "emi_affordability": affordable,
        "credit_risk_level": credit,
        "employment_risk": employment,
        "overall_risk_score": max(0.0, min(100.0, score)),
        "risk_summary": "",
    }


def template_summary(risk: RiskAssessment) -> str:
    return (
        f"Estimated EMI ₹{risk['emi_amount']:,.0f}/month at {ASSUMED_ANNUAL_RATE:g}%, debt-to-income "
        f"{risk['debt_to_income_ratio']:.0%}, EMI affordability: {risk['emi_affordability']}. "
        f"Credit risk {risk['credit_risk_level']}, employment risk {risk['employment_risk']}; "
        f"overall risk score {risk['overall_risk_score']:.0f}/100."
    )


@traceable(name="risk_assessor", tags=["phase-5", "agent"], run_type="chain")
def risk_assessor(state: LoanProcessingState) -> LoanProcessingState:
    """Compute the risk metrics from the collected data, then ask Gemini to summarise them in plain English."""
    with activation("risk_assessor"):
        risk = compute_risk(state.get("application_data", {}), state.get("applicant_data", {}))
        prose = write_text(
            "You are a credit risk analyst. In two or three plain sentences, summarise this loan's risk for a "
            "loan officer. Use only these figures and do not change them or add others.\n"
            f"Loan type: {state.get('application_data', {}).get('loan_type')}\n"
            f"Estimated EMI: ₹{risk['emi_amount']:,.0f} per month (12% p.a.)\n"
            f"Debt-to-income ratio: {risk['debt_to_income_ratio']:.0%}\n"
            f"EMI affordable (under 50% of income): {risk['emi_affordability']}\n"
            f"Credit risk: {risk['credit_risk_level']}; employment risk: {risk['employment_risk']}\n"
            f"Overall risk score: {risk['overall_risk_score']:.0f} out of 100 (higher is safer)"
        )
        risk["risk_summary"] = prose or template_summary(risk)
        message = (f"Risk score {risk['overall_risk_score']:.0f}/100 · credit {risk['credit_risk_level']} · "
                   f"employment {risk['employment_risk']} · EMI ₹{risk['emi_amount']:,.0f} "
                   f"(affordable: {risk['emi_affordability']}).")
        return update(state, "risk_assessor", message, risk_assessment=risk)
