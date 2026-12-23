"""Milestone 8: login protection, admin stats, API docs."""
from app.core.config import get_settings
from app.core.rate_limit import SlidingWindowLimiter, login_limiter
from app.main import app
from app.models.user import UserRole
from tests.conftest import API, PASSWORD, auth_header, login
from tests.test_emergency_reports import _photo, _report_body


def test_login_lockout(client, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "LOGIN_MAX_FAILED_ATTEMPTS", 3)
    login_limiter.cache_clear()
    make_user("victim@example.com")
    make_user("other@example.com")

    def attempt(email, password):
        return client.post(f"{API}/auth/login", json={"email": email, "password": password})

    assert attempt("victim@example.com", "wrong-1").status_code == 401
    assert attempt("victim@example.com", PASSWORD).status_code == 200  # success clears the count
    for _ in range(3):
        assert attempt("VICTIM@example.com", "wrong").json()["code"] == "invalid_credentials"
    r = attempt("victim@example.com", PASSWORD)  # even the right password is refused for now
    assert r.status_code == 429 and r.json()["code"] == "too_many_attempts"
    assert attempt("other@example.com", PASSWORD).status_code == 200  # other accounts unaffected
    for _ in range(4):  # unknown emails are limited too
        attempt("nobody@example.com", "x")
    assert attempt("nobody@example.com", "x").status_code == 429


def test_sliding_window_limiter(monkeypatch):
    import app.core.rate_limit as rl

    now = [1000.0]
    monkeypatch.setattr(rl.time, "monotonic", lambda: now[0])
    lim = SlidingWindowLimiter(2, 60)
    lim.hit("k")
    lim.hit("k")
    assert lim.retry_after("k") == 61 and lim.retry_after("other") == 0
    now[0] += 30
    assert lim.retry_after("k") == 31
    now[0] += 31
    assert lim.retry_after("k") == 0
    lim.hit("k")
    lim.reset("k")
    assert lim.retry_after("k") == 0


def test_admin_stats(client, make_user):
    make_user("admin@example.com", role=UserRole.ADMIN)
    ah = auth_header(login(client, "admin@example.com"))
    make_user("u@example.com")
    uh = auth_header(login(client, "u@example.com"))
    client.post(f"{API}/emergency-reports", headers=uh, json=_report_body([_photo(client, uh)]))

    assert client.get(f"{API}/admin/stats", headers=uh).status_code == 403
    s = client.get(f"{API}/admin/stats", headers=ah).json()
    assert s["users"]["total"] == 2 and s["users"]["by_role"] == {"USER": 1, "RESCUER": 0, "ADMIN": 1}
    assert s["emergencies"]["total"] == 1 and s["emergencies"]["open"] == 1
    assert s["emergencies"]["needs_admin"] == 1 and s["emergencies"]["by_status"]["UNDER_REVIEW"] == 1
    assert s["emergencies"]["last_24_hours"] == 1
    assert s["rescuers"] == {"by_approval": {"PENDING": 0, "APPROVED": 0, "REJECTED": 0}, "available_now": 0}
    assert s["lost_found"] == {"active_lost": 0, "active_found": 0, "reunited": 0, "resolved": 0,
                               "matches_suggested": 0}
    assert "animals" not in s  # personal records stay private


def test_openapi_documents_real_errors(client):
    spec = client.get("/openapi.json").json()
    assert spec["info"]["version"] == "1.0.0"
    schemas = spec["components"]["schemas"]
    assert "HTTPValidationError" not in schemas and "ErrorResponse" in schemas
    ops = [op for item in spec["paths"].values() for op in item.values()]
    assert len(ops) >= 70
    for op in ops:
        assert "4XX" in op["responses"]
        if "422" in op["responses"]:
            assert op["responses"]["422"]["content"]["application/json"]["schema"]["$ref"].endswith(
                "ValidationErrorResponse")
        if op.get("security"):
            assert "401" in op["responses"]
    # The documented shapes are the real ones
    r = client.post(f"{API}/auth/login", json={"email": "not-an-email", "password": ""})
    assert r.status_code == 422 and set(r.json()) == {"detail", "code", "errors"}
    r = client.get(f"{API}/users/me")
    assert r.status_code == 401 and set(r.json()) == {"detail", "code"}
    assert app.openapi() is app.openapi()  # built once
