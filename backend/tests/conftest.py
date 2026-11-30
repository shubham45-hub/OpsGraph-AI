from dataclasses import dataclass
from pathlib import Path
from secrets import token_hex

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from auth.dependencies import AuthService
from auth.middleware import browser_security
from auth.permissions import Role
from auth.router import router
from auth.schemas import UserPatch
from auth.security import dummy_hash, hash_password
from auth.settings import AuthSettings
from auth.store import AuthStore
from database import connection
from jobs import job_database
import main
from rag import vector_store


ORIGIN = "http://127.0.0.1:5173"
PASSWORD = "test-only long passphrase"
ADMIN_EMAIL = "owner@example.com"

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OPSGRAPH_JWT_KEY", token_hex(32))
    monkeypatch.setenv("OPSGRAPH_ORIGIN", ORIGIN)
    monkeypatch.setattr(main, "AuthStore", lambda: AuthStore(tmp_path / "security.db"))
    monkeypatch.setattr(main, "DATA_DIR", tmp_path)
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "incidents.db")
    monkeypatch.setattr(job_database, "JOB_DB", tmp_path / "jobs.db")
    monkeypatch.setattr(vector_store, "KNOWLEDGE_DB", tmp_path / "knowledge.db")

    with TestClient(main.app) as test_client:
        yield test_client


@dataclass
class SecurityFixture:
    app: FastAPI
    auth: AuthService
    admin_id: str

    def client(self, email: str | None = None, role: Role | None = None):
        client = TestClient(self.app, headers={"Origin": ORIGIN})
        if role is not None:
            assert email is not None
            user_id = self.auth.store.create(email, hash_password(PASSWORD))
            self.auth.store.update(self.admin_id, user_id, UserPatch(role=role, enabled=True))
        if email:
            login = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
            assert login.status_code == 200, login.text
        return client


def add_test_security(app: FastAPI, path: Path, *, install_routes: bool = True) -> SecurityFixture:
    store = AuthStore(path)
    store.initialize()
    admin_id = store.create(ADMIN_EMAIL, hash_password(PASSWORD), bootstrap=True)
    auth = AuthService(AuthSettings(bytes(range(32)), ORIGIN), store, dummy_hash())
    app.state.auth = auth
    if install_routes:
        app.middleware("http")(browser_security)
        app.include_router(router)
    return SecurityFixture(app, auth, admin_id)


@pytest.fixture
def security(tmp_path):
    return add_test_security(FastAPI(), tmp_path / "auth.db")
