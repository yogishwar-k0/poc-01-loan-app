"""Agent 3: document completeness, KYC and limit checks (pure rules, no LLM)."""
import multi_agent  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from langsmith import traceable
from multi_agent.common import activation, update
from multi_agent.state import ComplianceCheck, LoanProcessingState

REQUIRED_DOCS = {
    "personal": ["id_proof", "income_proof", "bank_statement"],
    "home": ["id_proof", "income_proof", "bank_statement", "property_docs", "employment_letter"],
    "auto": ["id_proof", "income_proof", "bank_statement"],
}
LOAN_LIMITS = {"personal": 2_500_000, "home": 50_000_000, "auto": 5_000_000}


def _doc_type(document: dict) -> str:
    value = document.get("doc_type")
    return str(getattr(value, "value", value))


def check_compliance(application: dict, documents: list[dict]) -> ComplianceCheck:
    loan_type = str(getattr(application.get("loan_type"), "value", application.get("loan_type")))
    uploaded = {_doc_type(d) for d in documents}
    missing = [doc for doc in REQUIRED_DOCS.get(loan_type, []) if doc not in uploaded]
    kyc_verified = any(_doc_type(d) == "id_proof" and d.get("verified") for d in documents)
    amount = float(application.get("amount_requested") or 0)
    limit = LOAN_LIMITS.get(loan_type)
    known_type = loan_type in REQUIRED_DOCS
    # An unknown loan type has no document list or limit to check against, so it must fail, not pass by default.
    within_limit = known_type and limit is not None and amount <= limit
    # Applicants carry no date of birth, so age can never be "explicitly out of bounds" here.
    age_eligible = True
    documents_complete = not missing
    passed = known_type and documents_complete and within_limit and age_eligible

    notes = []
    if missing:
        notes.append(f"Missing documents: {', '.join(missing)}.")
    if not kyc_verified:
        has_id_proof = any(_doc_type(d) == "id_proof" for d in documents)
        notes.append("KYC pending: the id_proof is uploaded but not yet verified." if has_id_proof
                     else "KYC not verified: no id_proof has been uploaded.")
    if not known_type:
        notes.append(f"Unknown loan type '{loan_type}': it cannot be checked against any document list or limit.")
    elif not within_limit:
        notes.append(f"Requested ₹{amount:,.0f} exceeds the {loan_type} loan limit of ₹{limit:,.0f}.")
    if passed and not notes:
        notes.append("All required documents are on file and the amount is within the limit.")
    return {
        "documents_complete": documents_complete,
        "missing_documents": missing,
        "kyc_verified": kyc_verified,
        "amount_within_limit": within_limit,
        "age_eligible": age_eligible,
        "compliance_passed": passed,
        "compliance_notes": " ".join(notes),
    }


@traceable(name="compliance_checker", tags=["phase-5", "agent"], run_type="chain")
def compliance_checker(state: LoanProcessingState) -> LoanProcessingState:
    """Check the required documents, KYC and amount limit for the application's loan type."""
    with activation("compliance_checker"):
        application = state.get("application_data", {})
        documents = state.get("documents") or application.get("documents", [])
        check = check_compliance(application, documents)
        message = f"Compliance {'passed' if check['compliance_passed'] else 'failed'}. {check['compliance_notes']}"
        return update(state, "compliance_checker", message, compliance_check=check)
