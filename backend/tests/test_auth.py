from tests.conftest import API, PASSWORD, auth_header, login


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register_returns_tokens_and_user_role(client):
    r = client.post(
        f"{API}/auth/register",
        json={"name": "Asha", "email": "Asha@Example.com", "phone": "+91 98765-43210",
              "password": PASSWORD},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["user"]["email"] == "asha@example.com"  # normalised
    assert body["user"]["role"] == "USER"
    assert body["user"]["phone"] == "+919876543210"
    assert "password_hash" not in body["user"]
    assert body["access_token"] and body["refresh_token"]


def test_register_cannot_choose_role(client):
    r = client.post(
        f"{API}/auth/register",
        json={"name": "Eve", "email": "eve@example.com", "password": PASSWORD, "role": "ADMIN"},
    )
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "USER"


def test_register_duplicate_email(client, make_user):
    make_user("dup@example.com")
    r = client.post(
        f"{API}/auth/register",
        json={"name": "Dup", "email": "DUP@example.com", "password": PASSWORD},
    )
    assert r.status_code == 409
    assert r.json()["code"] == "email_taken"


def test_register_weak_password_and_bad_phone(client):
    r = client.post(f"{API}/auth/register",
                    json={"name": "Bob", "email": "bob@example.com", "password": "short"})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error"
    r = client.post(f"{API}/auth/register",
                    json={"name": "Bob", "email": "bob@example.com", "password": "onlyletters"})
    assert r.status_code == 422
    r = client.post(f"{API}/auth/register",
                    json={"name": "Bob", "email": "bob@example.com", "password": PASSWORD,
                          "phone": "abc"})
    assert r.status_code == 422


def test_login_success_and_failures(client, make_user):
    make_user("login@example.com")
    assert login(client, "LOGIN@example.com")["user"]["email"] == "login@example.com"

    wrong = client.post(f"{API}/auth/login",
                        json={"email": "login@example.com", "password": "Wrong12345"})
    unknown = client.post(f"{API}/auth/login",
                          json={"email": "nobody@example.com", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()  # no hint whether the email exists


def test_me_requires_valid_token(client, make_user):
    make_user("me@example.com")
    tokens = login(client, "me@example.com")
    assert client.get(f"{API}/auth/me", headers=auth_header(tokens)).json()["email"] == "me@example.com"

    assert client.get(f"{API}/auth/me").status_code == 401
    bad = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert bad.status_code == 401 and bad.json()["code"] == "invalid_token"
    # A refresh token must not work as an access token.
    as_access = client.get(f"{API}/auth/me",
                           headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert as_access.status_code == 401


def test_refresh_flow(client, make_user):
    make_user("ref@example.com")
    tokens = login(client, "ref@example.com")
    r = client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    assert client.get(f"{API}/auth/me", headers=auth_header(r.json())).status_code == 200
    # An access token must not work as a refresh token.
    r = client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert r.status_code == 401


def test_logout_revokes_access_and_refresh(client, make_user):
    make_user("out@example.com")
    tokens = login(client, "out@example.com")
    assert client.post(f"{API}/auth/logout", headers=auth_header(tokens)).status_code == 200

    r = client.get(f"{API}/auth/me", headers=auth_header(tokens))
    assert r.status_code == 401 and r.json()["code"] == "token_revoked"
    r = client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 401
    # Logging in again works.
    assert client.get(f"{API}/auth/me", headers=auth_header(login(client, "out@example.com"))).status_code == 200
