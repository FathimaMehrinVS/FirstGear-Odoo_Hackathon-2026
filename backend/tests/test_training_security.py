from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.main import create_app
from scripts.seed_training import seed_master


def test_invalid_tokens_are_rejected_before_account_lookup():
    client = TestClient(create_app())
    key = settings.jwt_secret.get_secret_value()
    now = datetime.now(timezone.utc)
    for claims, signing_key in [
        ({"sub": "1", "exp": now - timedelta(seconds=30)}, key),
        ({"sub": "1"}, key),
        ({"sub": "1", "exp": now + timedelta(minutes=5)}, token_urlsafe(40)),
    ]:
        token = jwt.encode(claims, signing_key, algorithm="HS256")
        response = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401
        assert token not in response.text


def test_production_settings(monkeypatch):
    base = dict(app_env="production", database_url="postgresql://localhost/unused")
    for secret, origin in [("x" * 40, "https://example.org"), (token_urlsafe(40), "*")]:
        with pytest.raises(ValidationError):
            Settings(**base, jwt_secret=secret, cors_origins=origin)
    Settings(**base, jwt_secret=token_urlsafe(40), cors_origins="https://example.org")
    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(RuntimeError):
        seed_master(None)
    assert TestClient(create_app()).get("/docs").status_code == 404
