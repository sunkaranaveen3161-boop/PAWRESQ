from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import Forbidden, Unauthorized
from app.core.security import decode_token
from app.database.connection import get_db
from app.models.user import AccountStatus, User, UserRole

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None or creds.scheme.lower() != "bearer":
        raise Unauthorized()
    payload = decode_token(creds.credentials, expected_type="access")
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise Unauthorized("Invalid token", code="invalid_token") from None

    user = db.get(User, user_id)
    if user is None or user.token_version != payload["ver"]:
        raise Unauthorized("Token is no longer valid", code="token_revoked")
    if user.account_status != AccountStatus.ACTIVE:
        raise Forbidden("Account is deactivated")
    return user


def require_roles(*roles: UserRole) -> Callable[..., User]:
    """Dependency factory: `user = Depends(require_roles(UserRole.ADMIN))`."""

    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise Forbidden()
        return user

    return _checker


require_admin = require_roles(UserRole.ADMIN)
