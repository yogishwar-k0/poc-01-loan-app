from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.common import MAX_ID
from app.models.user import User, UserRole
from app.schemas.application import (
    ApplicationListResponse,
    ApplicationResponse,
    CreateApplicationSchema,
    StatusUpdateRequest,
)
from app.schemas.document import CreateDocumentSchema, DocumentResponse
from app.services import application_service
from app.utils.auth import get_current_user, require_roles
from app.utils.logging_config import log_operation

router = APIRouter(prefix="/applications", tags=["applications"])

_staff = require_roles(UserRole.loan_officer, UserRole.manager)


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: CreateApplicationSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    with log_operation("create_application", applicant_id=payload.applicant_id) as extra:
        application = application_service.create_application(db, payload, changed_by=current_user.email)
        extra["application_id"] = application.id
    return application


@router.get("", response_model=ApplicationListResponse)
def list_applications(
    # Plain strings (not enums) so invalid values return 400 rather than FastAPI's 422.
    status: Optional[str] = Query(default=None),
    loan_type: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    page: int = Query(default=1, ge=1, le=1_000_000),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    with log_operation("list_applications", filter_status=status, filter_loan_type=loan_type) as extra:
        items, total = application_service.list_applications(
            db, status=status, loan_type=loan_type, date_from=date_from, date_to=date_to, page=page, limit=limit
        )
        extra["total_count"] = total
    return {"items": items, "page": page, "limit": limit, "total_count": total}


@router.get("/{application_id}", response_model=ApplicationResponse)
def get_application(
    application_id: Annotated[int, Path(le=MAX_ID)],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    with log_operation("get_application", application_id=application_id):
        return application_service.get_application(db, application_id)


@router.patch("/{application_id}/status", response_model=ApplicationResponse)
def update_application_status(
    application_id: Annotated[int, Path(le=MAX_ID)],
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(_staff),
):
    with log_operation(
        "update_application_status", application_id=application_id, new_status=payload.new_status.value
    ):
        return application_service.update_status(
            db,
            application_id,
            payload.new_status,
            user=current_user,
            remarks=payload.remarks,
            override=payload.override,
        )


@router.post(
    "/{application_id}/documents", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED
)
def upload_document(
    application_id: Annotated[int, Path(le=MAX_ID)],
    payload: CreateDocumentSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    with log_operation("upload_document", application_id=application_id, doc_type=payload.doc_type.value) as extra:
        document = application_service.add_document(db, application_id, payload)
        extra["document_id"] = document.id
    return document


@router.get("/{application_id}/documents", response_model=list[DocumentResponse])
def list_documents(
    application_id: Annotated[int, Path(le=MAX_ID)],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    with log_operation("list_documents", application_id=application_id):
        return application_service.list_documents(db, application_id)


@router.patch("/{application_id}/documents/{document_id}/verify", response_model=DocumentResponse)
def verify_document(
    application_id: Annotated[int, Path(le=MAX_ID)],
    document_id: Annotated[int, Path(le=MAX_ID)],
    db: Session = Depends(get_db),
    current_user: User = Depends(_staff),
):
    with log_operation("verify_document", application_id=application_id, document_id=document_id):
        return application_service.verify_document(db, application_id, document_id)
