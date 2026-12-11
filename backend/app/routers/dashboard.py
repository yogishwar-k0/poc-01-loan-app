from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.application import DashboardSummary
from app.services import application_service
from app.utils.auth import get_current_user
from app.utils.logging_config import log_operation

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    with log_operation("dashboard_summary"):
        return application_service.get_dashboard_summary(db)
