from secrets import token_urlsafe

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.modules.auth.models import User
from app.modules.instructors.models import Instructor
from app.modules.scheduling.models import Skill
from scripts.demo_credentials import DEFAULT_DEMO_PASSWORD
from scripts.seed_training import seed_master


def test_bcrypt_salts_are_random_but_both_hashes_verify_same_demo_password():
    first_hash = hash_password(DEFAULT_DEMO_PASSWORD)
    second_hash = hash_password(DEFAULT_DEMO_PASSWORD)
    assert first_hash != second_hash
    assert verify_password(DEFAULT_DEMO_PASSWORD, first_hash)
    assert verify_password(DEFAULT_DEMO_PASSWORD, second_hash)


def test_training_seed_is_repeatable_and_caller_controls_commit(monkeypatch):
    engine = create_engine("sqlite://")
    for model in (User, Instructor, Skill):
        model.__table__.create(engine)
    with Session(engine) as db:
        monkeypatch.delenv("FIRSTGEAR_DEMO_PASSWORD", raising=False)
        seed_master(db)
        first = db.scalar(select(User).order_by(User.id))
        assert verify_password(DEFAULT_DEMO_PASSWORD, first.password_hash)
        first_hash = first.password_hash
        first.full_name = "Edited"
        seed_master(db)
        db.refresh(first)
        assert first.full_name == "Edited"
        assert first.password_hash == first_hash
        for model in (User, Instructor, Skill):
            assert db.scalar(select(func.count()).select_from(model)) == 10
        db.rollback()
        assert db.scalar(select(func.count()).select_from(User)) == 0


def test_training_seed_accepts_explicit_password_for_isolated_database(monkeypatch):
    engine = create_engine("sqlite://")
    for model in (User, Instructor, Skill):
        model.__table__.create(engine)
    password = token_urlsafe(24)
    with Session(engine) as db:
        monkeypatch.setenv("FIRSTGEAR_DEMO_PASSWORD", password)
        seed_master(db)
        first = db.scalar(select(User).order_by(User.id))
        assert verify_password(password, first.password_hash)
        assert not verify_password(DEFAULT_DEMO_PASSWORD, first.password_hash)
    engine.dispose()
