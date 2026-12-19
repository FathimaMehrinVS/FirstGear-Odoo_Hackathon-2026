from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.main import create_app


def test_health_and_errors():
    app = create_app()
    with Session(create_engine("sqlite://", connect_args={"check_same_thread": False})) as db:
        app.dependency_overrides[get_db] = lambda: db
        client = TestClient(app)
        response = client.get("/health")
        assert response.json() == {"status": "ok"}
        assert response.headers["X-Request-ID"]
        assert client.get("/missing").json()["code"] == "NOT_FOUND"
