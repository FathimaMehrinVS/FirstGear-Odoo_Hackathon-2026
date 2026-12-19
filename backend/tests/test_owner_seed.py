import pytest
from sqlalchemy.engine import make_url
from scripts.reset_demo import validate_target


def test_reset_target(monkeypatch):
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("FIRSTGEAR_RESET_CONFIRM", "firstgear_demo")
    local = "postgresql://127.0.0.1/firstgear_demo"
    validate_target(make_url(local))
    for url in ("postgresql://example.invalid/firstgear_demo", local+"?host=other",
                "postgresql://127.0.0.1/postgres", "sqlite://"):
        with pytest.raises(RuntimeError):
            validate_target(make_url(url))
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError):
        validate_target(make_url(local))
