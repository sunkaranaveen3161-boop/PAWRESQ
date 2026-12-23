"""Create the first ADMIN account (or promote an existing user to ADMIN).

Usage (from the backend/ folder, venv active):
    python -m scripts.create_admin --email admin@example.com --name "Admin"
The password is asked for interactively so it never appears in shell history.
"""
import argparse
import getpass
import sys

from pydantic import ValidationError

from app.database.connection import SessionLocal
from app.models.user import AccountStatus, UserRole
from app.schemas.user import UserRegister
from app.services.auth_service import create_user, get_user_by_email


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or promote a PAWRESQ admin")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Administrator")
    args = parser.parse_args()

    with SessionLocal() as db:
        existing = get_user_by_email(db, args.email)
        if existing:
            existing.role = UserRole.ADMIN
            existing.account_status = AccountStatus.ACTIVE
            existing.token_version += 1
            db.commit()
            print(f"Promoted existing user {existing.email} to ADMIN.")
            return 0

        password = getpass.getpass("Admin password: ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 1
        try:
            data = UserRegister(name=args.name, email=args.email, password=password)
        except ValidationError as e:
            print(f"Invalid input: {e}", file=sys.stderr)
            return 1
        user = create_user(db, data, role=UserRole.ADMIN)
        print(f"Created ADMIN {user.email} (id={user.id}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
