import re
from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

from app.models.user import AccountStatus, UserRole

_PHONE_RE = re.compile(r"^\+?[0-9]{7,15}$")


def _check_password(v: str) -> str:
    if len(v.encode("utf-8")) > 72:  # bcrypt only uses the first 72 bytes
        raise ValueError("Password is too long")
    if not (re.search(r"[A-Za-z]", v) and re.search(r"[0-9]", v)):
        raise ValueError("Password must contain at least one letter and one number")
    return v


def _check_phone(v: str | None) -> str | None:
    if v is None:
        return None
    cleaned = re.sub(r"[\s-]", "", v)
    if not _PHONE_RE.match(cleaned):
        raise ValueError("Invalid phone number")
    return cleaned


Password = Annotated[str, Field(min_length=8, max_length=64), AfterValidator(_check_password)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Phone = Annotated[str | None, AfterValidator(_check_phone)]


class UserRegister(BaseModel):
    name: Name
    email: EmailStr
    phone: Phone = None
    password: Password


class UserUpdate(BaseModel):
    name: Name | None = None
    phone: Phone = None


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: Password


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    phone: str | None
    role: UserRole
    account_status: AccountStatus
    created_at: datetime


class UserStatusUpdate(BaseModel):
    account_status: AccountStatus
