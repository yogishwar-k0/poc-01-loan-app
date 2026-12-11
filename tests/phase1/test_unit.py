"""Phase 1 unit tests — TC-01-P1-UNIT-01..08."""
import pytest
from pydantic import ValidationError

from app.models import ApplicationStatus
from app.schemas.applicant import CreateApplicantSchema
from app.schemas.application import CreateApplicationSchema
from app.schemas.document import CreateDocumentSchema
from app.services import applicant_service
from app.services.application_service import validate_status_transition
from app.utils.finance import calculate_emi

VALID_APPLICANT = {
    "name": "Priya Sharma",
    "email": "priya.sharma@example.com",
    "phone": "9123456789",
    "credit_score": 720,
    "annual_income": 850000.0,
    "employment_status": "salaried",
}

VALID_APPLICATION = {
    "applicant_id": 1,
    "loan_type": "personal",
    "amount_requested": 200000.0,
    "tenure_months": 24,
    "purpose": "Medical expenses",
}


def test_tc_01_p1_unit_01_create_applicant(db_session):
    """TC-01-P1-UNIT-01: create_applicant persists and returns id, created_at and exact fields."""
    applicant = applicant_service.create_applicant(db_session, CreateApplicantSchema(**VALID_APPLICANT))

    assert applicant.id is not None
    assert applicant.created_at is not None
    assert applicant.name == VALID_APPLICANT["name"]
    assert applicant.email == VALID_APPLICANT["email"]
    assert applicant.phone == VALID_APPLICANT["phone"]
    assert applicant.credit_score == VALID_APPLICANT["credit_score"]
    assert applicant.annual_income == VALID_APPLICANT["annual_income"]
    assert applicant.employment_status.value == "salaried"


def test_tc_01_p1_unit_02_invalid_email_rejected():
    """TC-01-P1-UNIT-02: an invalid email raises ValidationError mentioning 'email'."""
    with pytest.raises(ValidationError) as exc_info:
        CreateApplicantSchema(**{**VALID_APPLICANT, "email": "not-an-email"})
    assert "email" in str(exc_info.value)


def test_tc_01_p1_unit_03_calculate_emi():
    """TC-01-P1-UNIT-03: EMI for 5,00,000 at 12% over 36 months is ~16,607."""
    result = calculate_emi(principal=500000, annual_rate=12, tenure_months=36)
    assert 16597 <= result <= 16617
    assert result == 16607.15


def test_tc_01_p1_unit_04_amount_out_of_bounds():
    """TC-01-P1-UNIT-04: amount_requested outside 10,000..1,00,00,000 is rejected."""
    for amount in (5000, 15000000, -100, 0):
        with pytest.raises(ValidationError):
            CreateApplicationSchema(**{**VALID_APPLICATION, "amount_requested": amount})


def test_tc_01_p1_unit_05_valid_transition():
    """TC-01-P1-UNIT-05: submitted -> under_review is allowed."""
    result = validate_status_transition(ApplicationStatus.submitted, ApplicationStatus.under_review)
    assert result == True  # noqa: E712 (contract asserts equality with True)


def test_tc_01_p1_unit_06_backward_transition_rejected():
    """TC-01-P1-UNIT-06: approved -> submitted is not allowed (and does not raise)."""
    result = validate_status_transition(ApplicationStatus.approved, ApplicationStatus.submitted)
    assert result == False  # noqa: E712


def test_tc_01_p1_unit_07_document_type_validation():
    """TC-01-P1-UNIT-07: unknown doc_type is rejected, 'id_proof' is accepted."""
    with pytest.raises(ValidationError):
        CreateDocumentSchema(application_id=1, doc_type="passport_copy", file_name="passport.pdf")

    document = CreateDocumentSchema(application_id=1, doc_type="id_proof", file_name="aadhaar.pdf")
    assert document.doc_type.value == "id_proof"


def test_tc_01_p1_unit_08_credit_score_out_of_bounds():
    """TC-01-P1-UNIT-08: credit_score outside 300..900 is rejected."""
    for credit_score in (1200, 100, -1, 0):
        with pytest.raises(ValidationError):
            CreateApplicantSchema(**{**VALID_APPLICANT, "credit_score": credit_score})
