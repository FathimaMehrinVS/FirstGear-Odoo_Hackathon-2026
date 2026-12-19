import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.security import hash_password
from app.main import create_app
from app.modules.auth.models import User


@pytest.fixture(scope="module")
def password_hash():
    return hash_password("correct")


@pytest.mark.parametrize("role", ["owner", "staff", "instructor", "learner"])
def test_login_and_permissions(role, password_hash):
    app = create_app()

    @app.get("/owner")
    def owner(user=Depends(require_roles("owner"))):
        return user.id

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    User.__table__.create(engine)
    with Session(engine, expire_on_commit=False) as db:
        app.dependency_overrides[get_db] = lambda: db
        user = User(id=1, email="user@example.com", full_name="Test", role=role,
                    password_hash=password_hash)
        db.add(user)
        if role in ("learner", "instructor"):
            db.execute(text(f"CREATE TABLE {role}s (id INTEGER, user_id INTEGER, deleted_at TEXT, is_active BOOLEAN)"))
            db.execute(text(f"INSERT INTO {role}s VALUES (42, 1, NULL, TRUE)"))
        db.commit()
        client = TestClient(app)
        payload = {"email": user.email, "password": "wrong"}
        assert client.post("/v1/auth/login", json=payload).status_code == 401
        assert client.get("/v1/auth/me").status_code == 401
        payload["password"] = "correct"
        token = client.post("/v1/auth/login", json=payload).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        profile = client.get("/v1/auth/me").json()
        assert profile["role"] == role
        assert "password_hash" not in profile
        if role in ("learner", "instructor"):
            assert profile[role + "_id"] == 42
        assert client.get("/owner").status_code == (200 if role == "owner" else 403)
        if role in ("learner", "instructor"):
            db.execute(text(f"UPDATE {role}s SET deleted_at = CURRENT_TIMESTAMP"))
            db.commit()
            assert client.get("/v1/auth/me").status_code == 403
        user.is_active = False
        db.commit()
        assert client.get("/v1/auth/me").status_code == 401
