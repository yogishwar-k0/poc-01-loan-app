from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.application import ApplicationStatus

if TYPE_CHECKING:
    from app.models.application import LoanApplication


class StatusHistory(Base):
    __tablename__ = "status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("loan_applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    old_status: Mapped[ApplicationStatus | None] = mapped_column(SAEnum(ApplicationStatus), nullable=True)
    new_status: Mapped[ApplicationStatus] = mapped_column(SAEnum(ApplicationStatus), nullable=False)
    changed_by: Mapped[str] = mapped_column(String(150), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    remarks: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    application: Mapped["LoanApplication"] = relationship("LoanApplication", back_populates="status_history")
