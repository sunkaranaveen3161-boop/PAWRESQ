import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.exceptions import Unauthorized

TokenType = Literal["access", "refresh"]

# Used to keep login timing similar whether or not the email exists.
_DUMMY_HASH = bcrypt.hashpw(b"timing-equaliser", bcrypt.gensalt()).decode()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    target = password_hash or _DUMMY_HASH
    try:
        ok = bcrypt.checkpw(password.encode("utf-8"), target.encode("utf-8"))
    except ValueError:
        return False
    return ok and password_hash is not None


def create_token(user_id: int, role: str, token_version: int, token_type: TokenType) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    if token_type == "access":
        expires = now + timedelta(minutes=s.ACCESS_TOKEN_EXPIRE_MINUTES)
    else:
        expires = now + timedelta(days=s.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "role": role,
        "ver": token_version,
        "type": token_type,
        "iat": now,
        "exp": expires,
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, s.JWT_SECRET_KEY, algorithm=s.JWT_ALGORITHM)


def decode_token(token: str, expected_type: TokenType) -> dict:
    s = get_settings()
    try:
        payload = jwt.decode(
            token,
            s.JWT_SECRET_KEY,
            algorithms=[s.JWT_ALGORITHM],
            options={"require": ["sub", "exp", "type", "ver"]},
        )
    except jwt.ExpiredSignatureError:
        raise Unauthorized("Token has expired", code="token_expired") from None
    except jwt.PyJWTError:
        raise Unauthorized("Invalid token", code="invalid_token") from None
    if payload.get("type") != expected_type:
        raise Unauthorized("Invalid token type", code="invalid_token")
    return payload
