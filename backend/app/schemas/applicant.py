from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.applicant import EmploymentStatus
from app.schemas.common import UTCDateTime


class CreateApplicantSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=15)
    credit_score: Optional[int] = Field(default=None, ge=300, le=900)
    annual_income: float = Field(..., gt=0, le=1e12, allow_inf_nan=False)
    employment_status: EmploymentStatus


ApplicantCreate = CreateApplicantSchema


class ApplicantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    phone: str
    credit_score: Optional[int] = None
    annual_income: float
    employment_status: EmploymentStatus
    created_at: Optional[UTCDateTime] = None


class ApplicantListResponse(BaseModel):
    items: list[ApplicantResponse]
    page: int
    limit: int
    total_count: int
