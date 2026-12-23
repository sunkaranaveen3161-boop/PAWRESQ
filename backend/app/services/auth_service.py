from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Conflict, Forbidden, Unauthorized
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.models.user import AccountStatus, User, UserRole
from app.schemas.auth import TokenPair
from app.schemas.user import UserRegister


def normalise_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalise_email(email)))


def create_user(db: Session, data: UserRegister, role: UserRole = UserRole.USER, commit: bool = True) -> User:
    """Creates a user. Used by public registration (USER) and rescuer registration.
    commit=False only flushes, so the caller can add more rows in the same transaction."""
    if get_user_by_email(db, data.email) is not None:
        raise Conflict("email_taken", "An account with this email already exists") from None
    user = User(
        name=data.name,
        email=normalise_email(data.email),
        phone=data.phone,
        password_hash=hash_password(data.password),
        role=role,
        account_status=AccountStatus.ACTIVE,
        token_version=0,
    )
    db.add(user)
    try:
        if not commit:
            db.flush()
            return user
        db.commit()
    except IntegrityError:  # two simultaneous registrations with the same email
        db.rollback()
        raise Conflict("email_taken", "An account with this email already exists") from None
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = get_user_by_email(db, email)
    # verify_password always runs bcrypt, so unknown emails take the same time.
    if not verify_password(password, user.password_hash if user else None) or user is None:
        raise Unauthorized("Incorrect email or password", code="invalid_credentials")
    if user.account_status != AccountStatus.ACTIVE:
        raise Forbidden("Account is deactivated")
    return user


def issue_tokens(user: User) -> TokenPair:
    s = get_settings()
    return TokenPair(
        access_token=create_token(user.id, user.role.value, user.token_version, "access"),
        refresh_token=create_token(user.id, user.role.value, user.token_version, "refresh"),
        expires_in=s.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def refresh_tokens(db: Session, refresh_token: str) -> TokenPair:
    payload = decode_token(refresh_token, expected_type="refresh")
    try:
        user = db.get(User, int(payload["sub"]))
    except (TypeError, ValueError):
        raise Unauthorized("Invalid token", code="invalid_token") from None
    if user is None or user.token_version != payload["ver"]:
        raise Unauthorized("Token is no longer valid", code="token_revoked")
    if user.account_status != AccountStatus.ACTIVE:
        raise Forbidden("Account is deactivated")
    return issue_tokens(user)


def revoke_all_tokens(db: Session, user: User) -> None:
    """Logout: every previously issued access/refresh token for this user stops working."""
    user.token_version += 1
    db.commit()
