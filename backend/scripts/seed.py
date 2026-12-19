"""Run with python -m scripts.seed from backend."""
import os
from sqlalchemy import select
from app.core.db import SessionLocal
from scripts import seed_fleet, seed_front_office, seed_training


def seed_roles(db):
    from app.core.security import hash_password
    from app.modules.auth.models import User
    from app.modules.learners.models import Learner

    url = db.get_bind().url
    if (os.getenv("APP_ENV") not in {"local", "test"} or url.host != "127.0.0.1"
            or url.database not in {"firstgear_demo", "firstgear_test"}):
        raise RuntimeError("Use a disposable local database only")
    password = os.environ["FIRSTGEAR_DEMO_PASSWORD"]
    if not 12 <= len(password.encode()) <= 72:
        raise ValueError("Use 12 to 72 password bytes")
    for role in ("owner", "staff", "learner"):
        email = role + "@demo.test"
        user = db.scalar(select(User).where(User.email == email))
        if user:
            if user.role != role:
                raise ValueError("Existing role mismatch")
            continue
        user = User(full_name=role.title()+" Demo", email=email, role=role,
                    password_hash=hash_password(password))
        db.add(user)
        db.flush()
        if role == "learner":
            from app.modules.enrollment.models import Enrollment
            learner = db.scalar(select(Learner).join(Enrollment).where(
                Learner.user_id.is_(None), Learner.deleted_at.is_(None),
                Enrollment.status == "active").order_by(Learner.id))
            if not learner:
                raise ValueError("Expected an unlinked demo enrollment")
            learner.user_id = user.id


def populate(db):
    seed_training.seed_master(db)
    seed_front_office.seed_master(db)
    seed_fleet.seed_master(db)
    db.flush()
    seed_front_office.seed_history(db)
    db.flush()
    if os.getenv("FIRSTGEAR_SEED_ROLES") == "1":
        seed_roles(db)


def seed_all():
    with SessionLocal.begin() as db:
        populate(db)


if __name__ == "__main__":
    seed_all()
