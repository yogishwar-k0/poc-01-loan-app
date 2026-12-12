"""Agent 4: the underwriting decision. Rules decide; Gemini only explains."""
import multi_agent  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from langsmith import traceable
from multi_agent.common import activation, update, write_text
from multi_agent.state import LoanProcessingState

APPROVE_MIN_SCORE = 60
REJECT_BELOW_SCORE = 40


def decide(risk: dict, compliance: dict) -> tuple[str, str]:
    """Return `(decision, rule)` from the section 8.2 guardrails.

    APPROVE is only possible when compliance passed, so a failed compliance check can never be approved.
    """
    score = risk.get("overall_risk_score", 0)
    if not compliance.get("amount_within_limit", False) or not compliance.get("age_eligible", False):
        return "REJECT", "an unfixable compliance failure (amount over the limit or applicant ineligible)"
    if score < REJECT_BELOW_SCORE:
        return "REJECT", f"the overall risk score {score:.0f} is below {REJECT_BELOW_SCORE}"
    if not compliance.get("compliance_passed", False):
        return "REQUEST_MORE_INFO", "required documents are missing"
    if score >= APPROVE_MIN_SCORE and risk.get("emi_affordability") == "yes":
        return "APPROVE", f"compliance passed, risk score {score:.0f} and the EMI is affordable"
    if risk.get("emi_affordability") != "yes":
        return "REQUEST_MORE_INFO", "the EMI is not affordable at the stated income"
    return "REQUEST_MORE_INFO", f"the risk score {score:.0f} is borderline ({REJECT_BELOW_SCORE}-{APPROVE_MIN_SCORE})"


def template_reasoning(decision: str, rule: str, risk: dict, compliance: dict) -> str:
    return (
        f"Decision {decision}: {rule}. Risk score {risk.get('overall_risk_score', 0):.0f}/100 "
        f"(credit {risk.get('credit_risk_level', 'unknown')}, employment {risk.get('employment_risk', 'unknown')}, "
        f"EMI affordable: {risk.get('emi_affordability', 'unknown')}). {compliance.get('compliance_notes', '')}"
    ).strip()


@traceable(name="decision_maker", tags=["phase-5", "agent"], run_type="chain")
def decision_maker(state: LoanProcessingState) -> LoanProcessingState:
    """Combine the risk assessment and compliance check into APPROVE / REJECT / REQUEST_MORE_INFO."""
    with activation("decision_maker"):
        risk = state.get("risk_assessment") or {}
        compliance = state.get("compliance_check") or {}
        decision, rule = decide(risk, compliance)
        prose = write_text(
            "You are a senior loan underwriter. The decision below has already been made by policy rules; "
            "do not change it. In two or three sentences, explain it to the loan officer, citing the figures. "
            "Use only the facts given.\n"
            f"Decision: {decision}\nReason: {rule}\n"
            f"Risk: score {risk.get('overall_risk_score', 0):.0f}/100, credit {risk.get('credit_risk_level')}, "
            f"employment {risk.get('employment_risk')}, EMI affordable {risk.get('emi_affordability')}, "
            f"debt-to-income {risk.get('debt_to_income_ratio', 0):.0%}\n"
            f"Compliance: {compliance.get('compliance_notes', 'not checked')}",
            temperature=0.1,
        )
        reasoning = prose or template_reasoning(decision, rule, risk, compliance)
        return update(state, "decision_maker", f"Decision: {decision}.", final_decision=decision,
                      reasoning=reasoning)
