from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, API


def test_health_reports_ok(client):
    response = client.get(f"{API}/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_login_sets_http_only_cookie_and_returns_csrf_token(client):
    response = client.post(
        f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == ADMIN_EMAIL
    assert body["user"]["role"] == "super_admin"
    assert "password_hash" not in body["user"]
    assert body["csrf_token"]
    cookie = response.headers["set-cookie"].lower()
    assert "wedding_session=" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_login_is_case_insensitive_for_email(client):
    response = client.post(
        f"{API}/auth/login", json={"email": ADMIN_EMAIL.upper(), "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200


def test_wrong_password_and_unknown_email_give_the_same_error(client):
    wrong = client.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": "nope-nope-nope"})
    unknown = client.post(f"{API}/auth/login", json={"email": "who@example.com", "password": "nope-nope-nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["error"]["code"] == "invalid_credentials"


def test_login_is_rate_limited(client):
    for _ in range(5):
        response = client.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong-password"})
        assert response.status_code == 401
    blocked = client.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong-password"})
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    # Even the right password is refused while the limit is active.
    still_blocked = client.post(
        f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert still_blocked.status_code == 429


def test_invalid_login_body_uses_the_standard_error_format(client):
    response = client.post(f"{API}/auth/login", json={"email": "not-an-email", "password": ""})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_me_requires_a_session(client):
    response = client.get(f"{API}/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_me_returns_the_admin_and_csrf_token(admin_client):
    response = admin_client.get(f"{API}/auth/me")
    assert response.status_code == 200
    assert response.json()["user"]["email"] == ADMIN_EMAIL
    assert response.json()["csrf_token"] == admin_client.headers["X-CSRF-Token"]


def test_tampered_session_cookie_is_rejected(client):
    client.cookies.set("wedding_session", "not-a-real-token")
    assert client.get(f"{API}/auth/me").status_code == 401


def test_logout_ends_the_session(admin_client):
    assert admin_client.post(f"{API}/auth/logout").status_code == 204
    assert admin_client.get(f"{API}/auth/me").status_code == 401


def test_admin_routes_require_a_session(client):
    paths = [
        "/templates",
        "/admin/plans",
        "/admin/weddings",
        "/admin/weddings/stats",
    ]
    for path in paths:
        assert client.get(f"{API}{path}").status_code == 401, path


def test_state_changing_requests_need_the_csrf_token(session_client):
    body = {"name": "X", "slug": "csrf-test", "template_key": "minimal"}
    missing = session_client.post(f"{API}/templates", json=body)
    assert missing.status_code == 403
    assert missing.json()["error"]["code"] == "csrf_failed"

    wrong = session_client.post(f"{API}/templates", json=body, headers={"X-CSRF-Token": "wrong"})
    assert wrong.status_code == 403

    # Reading does not need the token.
    assert session_client.get(f"{API}/templates").status_code == 200
