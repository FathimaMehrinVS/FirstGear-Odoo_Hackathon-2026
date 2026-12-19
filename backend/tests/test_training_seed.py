from secrets import token_urlsafe

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.modules.auth.models import User
from app.modules.instructors.models import Instructor
from app.modules.scheduling.models import Skill
from scripts.seed_training import seed_master


def test_training_seed_is_repeatable_and_caller_controls_commit(monkeypatch):
    engine = create_engine("sqlite://")
    for model in (User, Instructor, Skill):
        model.__table__.create(engine)
    with Session(engine) as db:
        monkeypatch.delenv("FIRSTGEAR_DEMO_PASSWORD", raising=False)
        with pytest.raises(ValueError):
            seed_master(db)
        password = token_urlsafe(24)
        monkeypatch.setenv("FIRSTGEAR_DEMO_PASSWORD", password)
        seed_master(db)
        first = db.scalar(select(User).order_by(User.id))
        assert verify_password(password, first.password_hash)
        first.full_name = "Edited"
        monkeypatch.delenv("FIRSTGEAR_DEMO_PASSWORD")
        seed_master(db)
        db.refresh(first)
        assert first.full_name == "Edited"
        for model in (User, Instructor, Skill):
            assert db.scalar(select(func.count()).select_from(model)) == 10
        db.rollback()
        assert db.scalar(select(func.count()).select_from(User)) == 0
