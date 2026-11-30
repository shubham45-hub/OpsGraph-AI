from concurrent.futures import ThreadPoolExecutor
from secrets import token_bytes
from time import time
from uuid import uuid4

import jwt
import pytest
from fastapi import FastAPI

from auth.permissions import Permission, Role
from auth.rate_limit import RateLimits
from auth.schemas import UserPatch
from auth.security import ALGORITHM, AUDIENCE, ISSUER, hash_password
from auth.settings import COOKIE, AuthSettings
from auth.store import BootstrapConflict
from .conftest import ADMIN_EMAIL, ORIGIN, PASSWORD, add_test_security


def login(client, email, password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_bootstrap_is_atomic_and_never_promotes_existing_email(security):
    store = security.auth.store
    with store.connect() as db:
        db.execute("DELETE FROM users")
    encoded = hash_password(PASSWORD)
    pending = store.create(ADMIN_EMAIL, encoded)
    with pytest.raises(BootstrapConflict):
        store.create(ADMIN_EMAIL, encoded, bootstrap=True)
    assert store.credential(ADMIN_EMAIL)["id"] == pending
    assert store.credential(ADMIN_EMAIL)["role"] == Role.VIEWER

    def try_bootstrap(email):
        try:
            return store.create(email, encoded, bootstrap=True)
        except BootstrapConflict:
            return None

    with ThreadPoolExecutor(2) as pool:
        winners = list(pool.map(try_bootstrap, ["one@example.com", "two@example.com"]))
    assert len([winner for winner in winners if winner]) == 1


def test_registration_requires_activation_and_rejects_extra_fields(security):
    client = security.client()
    email = "new@example.com"
    body = {"email": email.upper(), "password": PASSWORD}
    assert client.post("/api/auth/register", json={**body, "role": "ADMIN"}).status_code == 422
    assert client.post("/api/auth/register", json={**body, "enabled": True}).status_code == 422
    assert client.post("/api/auth/register", json={**body, "password": "short12"}).status_code == 422
    assert client.post("/api/auth/register", json={**body, "email": "eight@example.com", "password": "long1234"}).status_code == 202
    first = client.post("/api/auth/register", json=body)
    assert first.status_code == 202
    assert first.json() == client.post("/api/auth/register", json=body).json()
    user = security.auth.store.credential(email)
    assert user["role"] == Role.VIEWER
    assert user["enabled"] == 0
    assert user["password_hash"].startswith("$argon2id$")
    assert PASSWORD not in user["password_hash"]
    assert login(client, email).json() == login(client, "unknown@example.com").json()
    assert login(client, email).status_code == 401

    admin = security.client(ADMIN_EMAIL)
    path = f"/api/auth/users/{user['id']}"
    assert admin.patch(path, json={"enabled": True, "role": "ADMIN"}).status_code == 422
    assert admin.patch(path, json={"enabled": True, "role": "VIEWER"}).status_code == 200
    assert login(client, email.upper()).json()["permissions"] == [Permission.READ]


def test_cookie_logout_and_validation_responses(security):
    client = security.client()
    marker = "secret-marker-for-test"
    invalid = client.post("/api/auth/register", json={"email": "invalid", "password": marker})
    assert invalid.status_code == 422
    assert marker not in invalid.text
    assert login(client, ADMIN_EMAIL, marker).status_code == 401

    response = login(client, ADMIN_EMAIL)
    assert response.status_code == 200
    token = client.cookies[COOKIE]
    header = response.headers["Set-Cookie"].lower()
    assert all(flag in header for flag in ("httponly", "samesite=strict", "path=/", "max-age=600"))
    assert token not in response.text
    assert response.headers["Cache-Control"] == "no-store"
    assert client.get("/api/auth/me").json()["user"]["role"] == Role.ADMIN
    assert login(client, ADMIN_EMAIL).status_code == 200
    previous = security.client()
    previous.cookies.set(COOKIE, token)
    assert previous.get("/api/auth/me").status_code == 401
    token = client.cookies[COOKIE]

    audit = client.get("/api/auth/audit").json()
    assert {"login_succeeded", "login_failed"} <= {row["event"] for row in audit}
    assert all(set(row) == {"id", "at", "event", "actor_id", "target_id", "action"} for row in audit)
    assert all(value not in str(audit) for value in (token, PASSWORD, marker, ADMIN_EMAIL))
    assert client.post("/api/auth/logout").status_code == 204
    stale = security.client()
    stale.cookies.set(COOKIE, token)
    assert stale.get("/api/auth/me").status_code == 401


def test_origin_is_required_even_for_login_or_logout(security):
    client = security.client(ADMIN_EMAIL)
    for origin in ("https://other.example", "null", ""):
        assert client.post("/api/auth/logout", headers={"Origin": origin}).status_code == 403
        assert client.post(
            "/api/auth/login", headers={"Origin": origin},
            json={"email": ADMIN_EMAIL, "password": PASSWORD},
        ).status_code == 403
    del client.headers["origin"]
    assert client.post("/api/auth/logout").status_code == 403
    assert client.get("/api/auth/me").status_code == 200
    assert client.get("/api/auth/me", headers={"Origin": "https://other.example"}).headers.get(
        "Access-Control-Allow-Origin"
    ) is None


def test_wrong_signature_audience_missing_claims_and_expiration(security):
    auth = security.auth
    client = security.client()
    now = int(time())
    claims = {
        "sub": security.admin_id, "jti": str(uuid4()), "iat": now - 60, "nbf": now - 60,
        "exp": now + 60, "iss": ISSUER, "aud": AUDIENCE,
    }
    variants = [
        ({**claims, "exp": now - 1}, auth.settings.key),
        ({**claims, "aud": "another-app"}, auth.settings.key),
        ({**claims, "iss": "another-issuer"}, auth.settings.key),
        ({**claims, "nbf": now + 60}, auth.settings.key),
        ({key: value for key, value in claims.items() if key != "exp"}, auth.settings.key),
        (claims, token_bytes(32)),
    ]
    for payload, key in variants:
        token = jwt.encode(payload, key, algorithm=ALGORITHM)
        assert auth.ticket(token) is None
        client.cookies.set(COOKIE, token)
        assert client.get("/api/auth/me").status_code == 401
    token = jwt.encode(claims, auth.settings.key, algorithm=ALGORITHM)
    assert auth.ticket(token) is not None
    client.cookies.set(COOKIE, token)
    assert client.get("/api/auth/me").status_code == 401


def test_role_changes_take_effect_without_reissuing_jwt(security):
    admin = security.client(ADMIN_EMAIL)
    l2 = security.client("engineer@example.com", Role.L2)
    user_id = l2.get("/api/auth/me").json()["user"]["id"]
    path = f"/api/auth/users/{user_id}"
    old_cookie = l2.cookies[COOKIE]
    assert Permission.REVIEW in l2.get("/api/auth/me").json()["permissions"]
    assert l2.get("/api/auth/users").status_code == 403
    assert l2.patch(path, json={"role": "L2", "enabled": True}).status_code == 403
    assert l2.get("/api/auth/audit").status_code == 403
    assert admin.patch(path, json={"role": "L1", "enabled": True}).status_code == 200
    assert l2.cookies[COOKIE] == old_cookie
    assert Permission.REVIEW not in l2.get("/api/auth/me").json()["permissions"]
    assert admin.patch(path, json={"role": "L1", "enabled": False}).status_code == 200
    assert l2.get("/api/auth/me").status_code == 401
    assert admin.patch(path, json={"role": "L1", "enabled": True}).status_code == 200
    assert l2.get("/api/auth/me").status_code == 401
    assert admin.patch(f"/api/auth/users/{security.admin_id}", json={"role": "VIEWER", "enabled": False}).status_code == 404
    assert admin.get("/api/auth/me").status_code == 200


def test_rate_limit_per_account_and_bounded_state(security, monkeypatch):
    client = security.client()
    for _ in range(8):
        assert login(client, "blocked@example.com", "wrong").status_code == 401
    throttled = login(client, "blocked@example.com", "wrong")
    assert throttled.status_code == 429
    assert int(throttled.headers["Retry-After"]) > 0
    assert login(client, "another@example.com", "wrong").status_code == 401
    for _ in range(11):
        assert login(client, "another@example.com", "wrong").status_code in {401, 429}
    assert login(client, "third@example.com", "wrong").status_code == 429

    limits = RateLimits(capacity=1)
    monkeypatch.setattr("auth.rate_limit.monotonic", lambda: 100.0)
    assert limits.take("scope", "one", 1, 60) == 0
    assert limits.take("scope", "two", 1, 60) > 0
    assert limits.take("scope", "one", 1, 60) == 60
    monkeypatch.setattr("auth.rate_limit.monotonic", lambda: 161.0)
    assert limits.take("scope", "two", 1, 60) == 0


def test_settings_reject_unsafe_http_and_mark_https_cookie_secure(security, monkeypatch):
    monkeypatch.delenv("OPSGRAPH_JWT_KEY", raising=False)
    with pytest.raises(RuntimeError):
        AuthSettings.from_env()
    monkeypatch.setenv("OPSGRAPH_JWT_KEY", token_bytes(32).hex())
    monkeypatch.setenv("OPSGRAPH_ORIGIN", "http://ops.example")
    with pytest.raises(RuntimeError):
        AuthSettings.from_env()
    monkeypatch.setenv("OPSGRAPH_ORIGIN", "https://ops.example")
    security.auth.settings = AuthSettings.from_env()
    token = security.client().post(
        "/api/auth/login", headers={"Origin": "https://ops.example"},
        json={"email": ADMIN_EMAIL, "password": PASSWORD},
    )
    assert token.status_code == 200
    assert "; Secure" in token.headers["Set-Cookie"]


def test_every_application_api_requires_a_session(tmp_path, monkeypatch):
    from main import app

    original_state = app.state
    monkeypatch.setattr(app, "state", FastAPI().state)
    harness = add_test_security(app, tmp_path / "auth.db", install_routes=False)
    client = harness.client()
    public = {
        ("GET", "/"), ("GET", "/health"),
        ("POST", "/api/auth/login"), ("POST", "/api/auth/register"), ("POST", "/api/auth/logout"),
    }
    paths = client.get("/openapi.json").json()["paths"]
    protected = set()
    for path, definitions in paths.items():
        for method in definitions:
            route = (method.upper(), path)
            if route in public:
                continue
            concrete = path.replace("{user_id}", str(uuid4())).replace("{incident_id}", "example")
            concrete = concrete.replace("{job_id}", "example").replace("{run_id}", "example")
            response = client.request(method, concrete)
            assert response.status_code == 401, (route, response.text)
            protected.add(route)
    assert ("GET", "/api/jobs/{job_id}/events") in protected
    assert ("GET", "/api/remediations/{run_id}/events") in protected
    assert original_state is not app.state


def test_idle_session_renews_only_on_activity(security, monkeypatch):
    now = time()
    monkeypatch.setattr("auth.security.time", lambda: now - 500)
    client = security.client(ADMIN_EMAIL)
    before = client.get("/api/auth/me").json()["expires_at"]
    assert client.get("/api/auth/me").json()["expires_at"] == before
    old_cookie = client.cookies[COOKIE]

    monkeypatch.setattr("auth.security.time", lambda: now)
    renewal = client.post("/api/auth/activity")
    assert renewal.status_code == 200
    until = renewal.json()["expires_at"]
    assert until == before + 500
    assert client.cookies[COOKIE] != old_cookie

    previous = security.client()
    previous.cookies.set(COOKIE, old_cookie)
    assert previous.get("/api/auth/me").status_code == 200

    monkeypatch.setattr("auth.store.time", lambda: until - 1)
    assert client.get("/api/auth/me").status_code == 200
    monkeypatch.setattr("auth.store.time", lambda: until)
    assert client.post("/api/auth/activity").status_code == 401
