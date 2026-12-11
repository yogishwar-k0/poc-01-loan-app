from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLoginSchema, UserRegisterSchema, UserResponse
from app.services import auth_service
from app.utils.auth import create_access_token, get_current_user
from app.utils.logging_config import log_operation

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterSchema, db: Session = Depends(get_db)):
    with log_operation("register_user", email=payload.email) as extra:
        user = auth_service.register_user(db, payload)
        extra["user_id"] = user.id
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginSchema, db: Session = Depends(get_db)):
    with log_operation("login", email=payload.email):
        user = auth_service.authenticate_user(db, payload)
        token, expires_in = create_access_token(user)
    return TokenResponse(access_token=token, expires_in=expires_in, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return current_user
