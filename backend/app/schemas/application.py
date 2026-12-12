from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.application import ApplicationStatus, LoanType
from app.schemas.applicant import ApplicantResponse
from app.schemas.common import MAX_ID, UTCDateTime
from app.schemas.document import DocumentResponse


class CreateApplicationSchema(BaseModel):
    applicant_id: int = Field(..., le=MAX_ID)
    loan_type: LoanType
    amount_requested: float = Field(..., ge=10000, le=10000000)
    tenure_months: int = Field(..., ge=6, le=360)
    purpose: str = Field(..., min_length=1, max_length=500)


ApplicationCreate = CreateApplicationSchema


class StatusUpdateRequest(BaseModel):
    new_status: ApplicationStatus
    remarks: Optional[str] = Field(default=None, max_length=1000)
    # Managers may bypass the transition rules for exceptional cases.
    override: bool = False


class StatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    old_status: Optional[ApplicationStatus] = None
    new_status: ApplicationStatus
    changed_by: str
    changed_at: Optional[UTCDateTime] = None
    remarks: Optional[str] = None


class ApplicationSummary(BaseModel):
    """Row shape for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    applicant_id: int
    applicant_name: Optional[str] = None
    loan_type: LoanType
    amount_requested: float
    tenure_months: int
    purpose: str
    status: ApplicationStatus
    submitted_at: Optional[UTCDateTime] = None
    updated_at: Optional[UTCDateTime] = None


class ApplicationResponse(ApplicationSummary):
    applicant: Optional[ApplicantResponse] = None
    documents: list[DocumentResponse] = []
    status_history: list[StatusHistoryResponse] = []


class ApplicationListResponse(BaseModel):
    items: list[ApplicationSummary]
    page: int
    limit: int
    total_count: int


class DashboardSummary(BaseModel):
    total_applications: int
    by_status: dict[str, int]
    by_loan_type: dict[str, int]
    total_amount_requested: float
