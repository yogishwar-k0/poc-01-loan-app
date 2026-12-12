"""Shared state for the underwriting graph (AGENTS.md section 8.1)."""
from typing import List, TypedDict


class RiskAssessment(TypedDict):
    debt_to_income_ratio: float
    emi_amount: float
    emi_affordability: str  # "yes" | "no"
    credit_risk_level: str  # "low" | "medium" | "high"
    employment_risk: str  # "low" | "medium" | "high"
    overall_risk_score: float  # 0-100, higher is safer
    risk_summary: str


class ComplianceCheck(TypedDict):
    documents_complete: bool
    missing_documents: List[str]
    kyc_verified: bool
    amount_within_limit: bool
    age_eligible: bool
    compliance_passed: bool
    compliance_notes: str


class LoanProcessingState(TypedDict):
    application_id: str
    applicant_data: dict
    application_data: dict
    documents: List[dict]
    risk_assessment: RiskAssessment
    compliance_check: ComplianceCheck
    final_decision: str  # "APPROVE" | "REJECT" | "REQUEST_MORE_INFO" ("" until decided)
    reasoning: str
    messages: List[dict]  # [{"agent": "<name>", "message": "..."}]
    current_agent: str
    errors: List[str]


def initial_state(application_id: str | int) -> LoanProcessingState:
    """A fresh state: empty containers and strings, ready for `data_collector`."""
    return {
        "application_id": str(application_id),
        "applicant_data": {},
        "application_data": {},
        "documents": [],
        "risk_assessment": {},  # type: ignore[typeddict-item]  (filled by risk_assessor)
        "compliance_check": {},  # type: ignore[typeddict-item]  (filled by compliance_checker)
        "final_decision": "",
        "reasoning": "",
        "messages": [],
        "current_agent": "",
        "errors": [],
    }
