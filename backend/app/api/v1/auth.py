from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import AppError, Unauthorized
from app.core.rate_limit import login_limiter
from app.database.connection import get_db
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, RefreshRequest, TokenPair
from app.schemas.common import Message
from app.schemas.user import UserOut, UserRegister
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(data: UserRegister, db: Session = Depends(get_db)):
    """Public-user registration. Rescuers register via /rescuers/register (milestone 4)."""
    user = auth_service.create_user(db, data)
    tokens = auth_service.issue_tokens(user)
    return AuthResponse(**tokens.model_dump(), user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(data: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """After LOGIN_MAX_FAILED_ATTEMPTS (10) wrong passwords for one email from one address within
    LOGIN_LOCKOUT_MINUTES (15), further attempts get 429 `too_many_attempts` until the window passes."""
    limiter = login_limiter()
    key = f"{data.email.lower()}|{request.client.host if request.client else '-'}"
    wait = limiter.retry_after(key)
    if wait:
        raise AppError(429, "too_many_attempts",
                       f"Too many failed login attempts. Try again in {wait // 60 + 1} minutes.")
    try:
        user = auth_service.authenticate(db, data.email, data.password)
    except Unauthorized:
        limiter.hit(key)
        raise
    limiter.reset(key)
    tokens = auth_service.issue_tokens(user)
    return AuthResponse(**tokens.model_dump(), user=UserOut.model_validate(user))


@router.post("/refresh", response_model=TokenPair)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)):
    return auth_service.refresh_tokens(db, data.refresh_token)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/logout", response_model=Message)
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Revokes every token issued to this user (all devices)."""
    auth_service.revoke_all_tokens(db, user)
    return Message(message="Logged out")
