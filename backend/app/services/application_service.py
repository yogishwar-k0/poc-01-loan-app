"""Loan application lifecycle: creation, status workflow, documents and dashboard stats."""
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.applicant import Applicant
from app.models.application import ApplicationStatus, LoanApplication, LoanType
from app.models.document import Document
from app.models.status_history import StatusHistory
from app.models.user import User, UserRole
from app.schemas.application import CreateApplicationSchema
from app.schemas.document import CreateDocumentSchema
from app.services.exceptions import (
    InvalidFilterError,
    InvalidTransitionError,
    NotFoundError,
    PermissionDeniedError,
)
from app.utils.otel_config import db_span

ALLOWED_TRANSITIONS: dict[ApplicationStatus, list[ApplicationStatus]] = {
    ApplicationStatus.submitted: [ApplicationStatus.under_review],
    ApplicationStatus.under_review: [ApplicationStatus.approved, ApplicationStatus.rejected],
    ApplicationStatus.approved: [ApplicationStatus.disbursed],
    ApplicationStatus.rejected: [],
    ApplicationStatus.disbursed: [],
}


def _to_status(value: ApplicationStatus | str) -> ApplicationStatus | None:
    try:
        return ApplicationStatus(value.value if isinstance(value, ApplicationStatus) else str(value).strip().lower())
    except ValueError:
        return None


def validate_status_transition(current: ApplicationStatus | str, new: ApplicationStatus | str) -> bool:
    """Return True if `current -> new` is an allowed forward transition. Never raises."""
    current_status, new_status = _to_status(current), _to_status(new)
    if current_status is None or new_status is None:
        return False
    return new_status in ALLOWED_TRANSITIONS[current_status]


def create_application(db: Session, data: CreateApplicationSchema | dict, changed_by: str) -> LoanApplication:
    if isinstance(data, dict):
        data = CreateApplicationSchema(**data)
    with db_span("select", "applicants"):
        if db.get(Applicant, data.applicant_id) is None:
            raise NotFoundError(f"Applicant {data.applicant_id} not found")

    application = LoanApplication(**data.model_dump(), status=ApplicationStatus.submitted)
    application.status_history.append(
        StatusHistory(
            old_status=None,
            new_status=ApplicationStatus.submitted,
            changed_by=changed_by,
            remarks="Application submitted",
        )
    )
    with db_span("insert", "loan_applications"):
        db.add(application)
        db.commit()
    return get_application(db, application.id)


def get_application(db: Session, application_id: int) -> LoanApplication:
    with db_span("select", "loan_applications"):
        application = db.scalar(
            select(LoanApplication)
            .where(LoanApplication.id == application_id)
            .options(
                joinedload(LoanApplication.applicant),
                selectinload(LoanApplication.documents),
                selectinload(LoanApplication.status_history),
            )
            .execution_options(populate_existing=True)
        )
    if application is None:
        raise NotFoundError(f"Application {application_id} not found")
    return application


def _parse_enum_filter(enum_cls, value: str | None, field: str):
    if value is None or value.strip() == "":
        return None
    try:
        return enum_cls(value.strip().lower())
    except ValueError:
        allowed = ", ".join(e.value for e in enum_cls)
        raise InvalidFilterError(f"Invalid {field} '{value}'. Allowed values: {allowed}")


def list_applications(
    db: Session,
    status: str | None = None,
    loan_type: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = 1,
    limit: int = 20,
) -> tuple[list[LoanApplication], int]:
    status_filter = _parse_enum_filter(ApplicationStatus, status, "status")
    loan_type_filter = _parse_enum_filter(LoanType, loan_type, "loan_type")

    conditions = []
    if status_filter is not None:
        conditions.append(LoanApplication.status == status_filter)
    if loan_type_filter is not None:
        conditions.append(LoanApplication.loan_type == loan_type_filter)
    if date_from is not None:
        conditions.append(LoanApplication.submitted_at >= datetime.combine(date_from, time.min))
    if date_to is not None:
        conditions.append(LoanApplication.submitted_at < datetime.combine(date_to + timedelta(days=1), time.min))

    with db_span("select", "loan_applications"):
        total = db.scalar(select(func.count(LoanApplication.id)).where(*conditions)) or 0
        items = db.scalars(
            select(LoanApplication)
            .where(*conditions)
            .options(joinedload(LoanApplication.applicant))
            .order_by(LoanApplication.submitted_at.desc(), LoanApplication.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        ).all()
    return list(items), total


def update_status(
    db: Session,
    application_id: int,
    new_status: ApplicationStatus | str,
    user: User,
    remarks: str | None = None,
    override: bool = False,
) -> LoanApplication:
    application = get_application(db, application_id)
    target = _to_status(new_status)
    if target is None:
        raise InvalidTransitionError(f"Invalid status transition: unknown status '{new_status}'")

    if override and user.role != UserRole.manager:
        raise PermissionDeniedError("Only a manager can override status transition rules")
    if target == ApplicationStatus.disbursed and user.role != UserRole.manager:
        raise PermissionDeniedError("Only a manager can disburse an approved application")

    current = application.status
    if current == target:
        raise InvalidTransitionError(f"Invalid status transition: application is already '{current.value}'")
    if not override and not validate_status_transition(current, target):
        raise InvalidTransitionError(f"Invalid status transition from '{current.value}' to '{target.value}'")

    with db_span("update", "loan_applications"):
        # Compare-and-set: the UPDATE only matches while the status is still what was validated above, so two
        # concurrent requests cannot both succeed and write contradictory history. updated_at is set explicitly
        # so it changes even within the same second as creation.
        claimed = db.execute(
            update(LoanApplication)
            .where(LoanApplication.id == application_id, LoanApplication.status == current)
            .values(status=target, updated_at=func.now())
            .execution_options(synchronize_session=False)
        )
        if claimed.rowcount != 1:
            db.rollback()
            raise InvalidTransitionError(
                "Invalid status transition: the application was changed by another request; reload and try again"
            )
        db.add(StatusHistory(application_id=application_id, old_status=current, new_status=target,
                             changed_by=user.email, remarks=remarks))
        db.commit()
    return get_application(db, application_id)


def add_document(db: Session, application_id: int, data: CreateDocumentSchema | dict) -> Document:
    if isinstance(data, dict):
        data = CreateDocumentSchema(**data)
    with db_span("select", "loan_applications"):
        if db.get(LoanApplication, application_id) is None:
            raise NotFoundError(f"Application {application_id} not found")
    document = Document(
        application_id=application_id, doc_type=data.doc_type, file_name=data.file_name, verified=False
    )
    with db_span("insert", "documents"):
        db.add(document)
        db.commit()
        db.refresh(document)
    return document


def list_documents(db: Session, application_id: int) -> list[Document]:
    with db_span("select", "documents"):
        if db.get(LoanApplication, application_id) is None:
            raise NotFoundError(f"Application {application_id} not found")
        return list(
            db.scalars(
                select(Document).where(Document.application_id == application_id).order_by(Document.id)
            ).all()
        )


def verify_document(db: Session, application_id: int, document_id: int, verified: bool = True) -> Document:
    with db_span("select", "documents"):
        document = db.scalar(
            select(Document).where(Document.id == document_id, Document.application_id == application_id)
        )
    if document is None:
        raise NotFoundError(f"Document {document_id} not found for application {application_id}")
    document.verified = verified
    with db_span("update", "documents"):
        db.commit()
        db.refresh(document)
    return document


def get_dashboard_summary(db: Session) -> dict:
    with db_span("aggregate", "loan_applications"):
        by_status_rows = db.execute(
            select(LoanApplication.status, func.count(LoanApplication.id)).group_by(LoanApplication.status)
        ).all()
        by_type_rows = db.execute(
            select(LoanApplication.loan_type, func.count(LoanApplication.id)).group_by(LoanApplication.loan_type)
        ).all()
        total_amount = db.scalar(select(func.coalesce(func.sum(LoanApplication.amount_requested), 0.0)))

    by_status = {s.value: 0 for s in ApplicationStatus}
    by_status.update({s.value: count for s, count in by_status_rows})
    by_loan_type = {t.value: 0 for t in LoanType}
    by_loan_type.update({t.value: count for t, count in by_type_rows})
    return {
        "total_applications": sum(by_status.values()),
        "by_status": by_status,
        "by_loan_type": by_loan_type,
        "total_amount_requested": float(total_amount or 0.0),
    }
