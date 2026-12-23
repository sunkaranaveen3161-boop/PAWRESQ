import os
import tempfile

# Test settings must be in place before the app (and its settings cache) is imported.
os.environ["JWT_SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256-0123456789"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["CORS_ORIGINS"] = ""
os.environ["STORAGE_BACKEND"] = "local"
os.environ["LOCAL_UPLOAD_DIR"] = tempfile.mkdtemp(prefix="pawresq-test-uploads-")
os.environ["PUBLIC_BASE_URL"] = "http://testserver"  # TestClient's host, so links work in tests
os.environ["MAX_IMAGE_MB"] = "1"
os.environ["MAX_PENDING_UPLOADS_PER_USER"] = "3"
os.environ["SCHEDULER_ENABLED"] = "false"  # tests call the jobs directly
os.environ["GROQ_API_KEY"] = ""  # AI description off unless a test fakes the client
os.environ["IMAGE_MATCHING_ENABLED"] = "false"  # no CLIP download in tests; matching tests use fakes
os.environ["CHROMA_PATH"] = tempfile.mkdtemp(prefix="pawresq-test-chroma-")
os.environ["ASSISTANT_ENABLED"] = "false"  # assistant tests use a fake knowledge base

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.rate_limit import assistant_limiter, login_limiter  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.connection import get_db, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import UserRole  # noqa: E402
from app.schemas.user import UserRegister  # noqa: E402
from app.services.auth_service import create_user  # noqa: E402

API = "/api/v1"
PASSWORD = "Passw0rd123"


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    # Enforce foreign keys like MySQL does (SQLite ignores them unless asked).
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    session.info["factory"] = TestingSession
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def _override():
        try:
            yield db_session
        except Exception:
            db_session.rollback()  # same as get_db: a failed request leaves nothing behind
            raise

    app.dependency_overrides[get_db] = _override
    # Background tasks open their own session on the same in-memory database.
    app.dependency_overrides[get_session_factory] = lambda: db_session.info["factory"]
    login_limiter.cache_clear()  # in-memory counters must not leak between tests
    assistant_limiter.cache_clear()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    login_limiter.cache_clear()
    assistant_limiter.cache_clear()


@pytest.fixture()
def make_user(db_session):
    """Create a user directly in the DB: make_user("a@x.com", role=UserRole.ADMIN)."""
    counter = {"n": 0}

    def _make(email: str | None = None, role: UserRole = UserRole.USER, password: str = PASSWORD):
        counter["n"] += 1
        email = email or f"user{counter['n']}@example.com"
        return create_user(
            db_session, UserRegister(name="Test User", email=email, password=password), role=role
        )

    return _make


def login(client: TestClient, email: str, password: str = PASSWORD) -> dict:
    r = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def auth_header(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}
