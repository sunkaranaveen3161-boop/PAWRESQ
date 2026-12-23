from app.models.user import UserRole
from tests.conftest import API, PASSWORD, auth_header, login


def test_update_profile(client, make_user):
    make_user("p@example.com")
    h = auth_header(login(client, "p@example.com"))
    r = client.put(f"{API}/users/me", headers=h, json={"name": "New Name", "phone": "9876543210"})
    assert r.status_code == 200
    assert r.json()["name"] == "New Name" and r.json()["phone"] == "9876543210"
    # Fields not sent stay unchanged.
    r = client.put(f"{API}/users/me", headers=h, json={"phone": None})
    assert r.json()["name"] == "New Name" and r.json()["phone"] is None
    # Email / role cannot be changed here.
    r = client.put(f"{API}/users/me", headers=h, json={"role": "ADMIN", "email": "x@example.com"})
    assert r.json()["role"] == "USER" and r.json()["email"] == "p@example.com"


def test_change_password_logs_out_everywhere(client, make_user):
    make_user("pw@example.com")
    tokens = login(client, "pw@example.com")
    h = auth_header(tokens)
    r = client.put(f"{API}/users/me/password", headers=h,
                   json={"current_password": "Wrong12345", "new_password": "NewPassw0rd"})
    assert r.status_code == 400 and r.json()["code"] == "wrong_password"

    r = client.put(f"{API}/users/me/password", headers=h,
                   json={"current_password": PASSWORD, "new_password": "NewPassw0rd"})
    assert r.status_code == 200
    assert client.get(f"{API}/auth/me", headers=h).status_code == 401
    login(client, "pw@example.com", "NewPassw0rd")


def test_admin_endpoints_require_admin(client, make_user):
    make_user("plain@example.com")
    make_user("rescuer@example.com", role=UserRole.RESCUER)
    for email in ("plain@example.com", "rescuer@example.com"):
        h = auth_header(login(client, email))
        assert client.get(f"{API}/admin/users", headers=h).status_code == 403
    assert client.get(f"{API}/admin/users").status_code == 401


def test_admin_lists_and_filters_users(client, make_user):
    make_user("admin@example.com", role=UserRole.ADMIN)
    make_user("u1@example.com")
    make_user("r1@example.com", role=UserRole.RESCUER)
    h = auth_header(login(client, "admin@example.com"))

    r = client.get(f"{API}/admin/users", headers=h)
    assert r.status_code == 200 and r.json()["total"] == 3
    r = client.get(f"{API}/admin/users", headers=h, params={"role": "RESCUER"})
    assert [u["email"] for u in r.json()["items"]] == ["r1@example.com"]
    r = client.get(f"{API}/admin/users", headers=h, params={"search": "u1"})
    assert r.json()["total"] == 1
    r = client.get(f"{API}/admin/users", headers=h, params={"page_size": 1, "page": 2})
    assert len(r.json()["items"]) == 1 and r.json()["total"] == 3


def test_admin_deactivate_and_reactivate(client, make_user):
    admin = make_user("admin@example.com", role=UserRole.ADMIN)
    target = make_user("target@example.com")
    ah = auth_header(login(client, "admin@example.com"))
    th = auth_header(login(client, "target@example.com"))

    r = client.put(f"{API}/admin/users/{target.id}/status", headers=ah,
                   json={"account_status": "INACTIVE"})
    assert r.status_code == 200 and r.json()["account_status"] == "INACTIVE"
    # Existing session is cut off and new logins are refused.
    assert client.get(f"{API}/auth/me", headers=th).status_code == 401
    r = client.post(f"{API}/auth/login", json={"email": "target@example.com", "password": PASSWORD})
    assert r.status_code == 403

    client.put(f"{API}/admin/users/{target.id}/status", headers=ah, json={"account_status": "ACTIVE"})
    login(client, "target@example.com")

    # Admin cannot lock themselves out; unknown user is 404.
    r = client.put(f"{API}/admin/users/{admin.id}/status", headers=ah,
                   json={"account_status": "INACTIVE"})
    assert r.status_code == 400 and r.json()["code"] == "cannot_change_self"
    assert client.put(f"{API}/admin/users/9999/status", headers=ah,
                      json={"account_status": "INACTIVE"}).status_code == 404
