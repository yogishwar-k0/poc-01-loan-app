from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.common import MAX_ID
from app.models.user import User
from app.schemas.applicant import ApplicantListResponse, ApplicantResponse, CreateApplicantSchema
from app.services import applicant_service
from app.utils.auth import get_current_user
from app.utils.logging_config import log_operation

router = APIRouter(prefix="/applicants", tags=["applicants"])


@router.post("", response_model=ApplicantResponse, status_code=status.HTTP_201_CREATED)
def create_applicant(
    payload: CreateApplicantSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    with log_operation("create_applicant", user_id=current_user.id) as extra:
        applicant = applicant_service.create_applicant(db, payload)
        extra["applicant_id"] = applicant.id
    return applicant


@router.get("", response_model=ApplicantListResponse)
def list_applicants(
    search: Optional[str] = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1, le=1_000_000),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    with log_operation("list_applicants") as extra:
        items, total = applicant_service.list_applicants(db, search=search, page=page, limit=limit)
        extra["total_count"] = total
    return {"items": items, "page": page, "limit": limit, "total_count": total}


@router.get("/{applicant_id}", response_model=ApplicantResponse)
def get_applicant(
    applicant_id: Annotated[int, Path(le=MAX_ID)],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    with log_operation("get_applicant", applicant_id=applicant_id):
        return applicant_service.get_applicant(db, applicant_id)
