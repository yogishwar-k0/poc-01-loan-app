from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum as SAEnum, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.applicant import Applicant
    from app.models.document import Document
    from app.models.status_history import StatusHistory


class LoanType(str, Enum):
    personal = "personal"
    home = "home"
    auto = "auto"


class ApplicationStatus(str, Enum):
    submitted = "submitted"
    under_review = "under_review"
    approved = "approved"
    rejected = "rejected"
    disbursed = "disbursed"


class LoanApplication(Base):
    __tablename__ = "loan_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("applicants.id"), nullable=False, index=True)
    loan_type: Mapped[LoanType] = mapped_column(SAEnum(LoanType), nullable=False)
    amount_requested: Mapped[float] = mapped_column(Float, nullable=False)
    tenure_months: Mapped[int] = mapped_column(Integer, nullable=False)
    purpose: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[ApplicationStatus] = mapped_column(
        SAEnum(ApplicationStatus), default=ApplicationStatus.submitted, nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    applicant: Mapped["Applicant"] = relationship("Applicant", back_populates="applications")
    documents: Mapped[list["Document"]] = relationship(
        "Document", back_populates="application", cascade="all, delete-orphan", passive_deletes=True
    )
    # SQLite's CURRENT_TIMESTAMP has 1-second resolution, so id breaks ties within the same second.
    status_history: Mapped[list["StatusHistory"]] = relationship(
        "StatusHistory",
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="[StatusHistory.changed_at.asc(), StatusHistory.id.asc()]",
        passive_deletes=True,
    )

    @property
    def applicant_name(self) -> str | None:
        return self.applicant.name if self.applicant is not None else None
