from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum as SAEnum, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.application import LoanApplication


class EmploymentStatus(str, Enum):
    salaried = "salaried"
    self_employed = "self_employed"
    unemployed = "unemployed"


class Applicant(Base):
    __tablename__ = "applicants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(15), nullable=False)
    credit_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    annual_income: Mapped[float] = mapped_column(Float, nullable=False)
    employment_status: Mapped[EmploymentStatus] = mapped_column(SAEnum(EmploymentStatus), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    applications: Mapped[list["LoanApplication"]] = relationship("LoanApplication", back_populates="applicant")
