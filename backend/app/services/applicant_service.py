"""Applicant persistence helpers."""
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.applicant import Applicant
from app.schemas.applicant import CreateApplicantSchema
from app.services.exceptions import ConflictError, NotFoundError
from app.utils.otel_config import db_span


def create_applicant(db: Session, data: CreateApplicantSchema | dict) -> Applicant:
    if isinstance(data, dict):
        data = CreateApplicantSchema(**data)
    email = data.email.lower()
    with db_span("select", "applicants"):
        if db.scalar(select(Applicant.id).where(Applicant.email == email)) is not None:
            raise ConflictError(f"An applicant with email '{email}' already exists")

    applicant = Applicant(**data.model_dump(exclude={"email"}), email=email)
    with db_span("insert", "applicants"):
        db.add(applicant)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise ConflictError(f"An applicant with email '{email}' already exists")
        db.refresh(applicant)
    return applicant


def get_applicant(db: Session, applicant_id: int) -> Applicant:
    with db_span("select", "applicants"):
        applicant = db.get(Applicant, applicant_id)
    if applicant is None:
        raise NotFoundError(f"Applicant {applicant_id} not found")
    return applicant


def list_applicants(
    db: Session, search: str | None = None, page: int = 1, limit: int = 20
) -> tuple[list[Applicant], int]:
    query = select(Applicant)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(or_(Applicant.name.ilike(pattern), Applicant.email.ilike(pattern)))
    with db_span("select", "applicants"):
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        items = db.scalars(
            query.order_by(Applicant.id.desc()).offset((page - 1) * limit).limit(limit)
        ).all()
    return list(items), total
