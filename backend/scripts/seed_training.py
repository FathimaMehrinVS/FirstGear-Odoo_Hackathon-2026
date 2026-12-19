"""Demo-only training records. The caller owns the transaction."""
import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.modules.auth.models import User
from app.modules.instructors.models import Instructor
from app.modules.scheduling.models import Skill

TEACHERS = (
    ("Anita", "female", "both", "both"),
    ("Arun", "male", "both", "both"),
    ("Maya", "female", "morning", "car"),
    ("Dev", "male", "evening", "car"),
    ("Meera", "female", "evening", "both"),
    ("Ravi", "male", "morning", "both"),
    ("Sara", "female", "morning", "scooter"),
    ("Ajay", "male", "evening", "scooter"),
    ("Riya", "female", "evening", "car"),
    ("Kiran", "male", "morning", "car"),
)
SKILLS = {
    "car": ("Mirror checks", "Clutch control", "Lane discipline", "Hill start", "Parking"),
    "scooter": ("Balance", "Braking", "Turning", "Road awareness", "Figure eight"),
}


def seed_master(db: Session) -> None:
    """Insert missing profiles and skills without resetting existing demo data."""
    if settings.app_env.strip().lower() in {"production", "prod"}:
        raise RuntimeError("Demo training seeds are disabled in production")
    for number, (name, gender, shift, vehicle) in enumerate(TEACHERS, 1):
        email = f"instructor{number:02d}@firstgear.test"
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            password = os.environ.get("FIRSTGEAR_DEMO_PASSWORD")
            if not password or len(password) < 12:
                raise ValueError("Set FIRSTGEAR_DEMO_PASSWORD for new demo accounts (12+ characters)")
            user = User(full_name=name, email=email, role="instructor",
                        password_hash=hash_password(password))
            db.add(user)
            db.flush()
        if user.role != "instructor" or not user.is_active or user.deleted_at:
            raise ValueError("Demo email belongs to an incompatible account")
        if db.scalar(select(Instructor.id).where(Instructor.user_id == user.id)) is None:
            db.add(Instructor(user_id=user.id, gender=gender, shift=shift, hourly_rate=250,
                              can_teach_car=vehicle != "scooter", can_teach_scooter=vehicle != "car"))
    for kind, names in SKILLS.items():
        for order, name in enumerate(names, 1):
            code = (kind + "_" + name.replace(" ", "_")).upper()
            if db.scalar(select(Skill.id).where(Skill.code == code)) is None:
                db.add(Skill(code=code, name=name, vehicle_type=kind, sort_order=order))
    db.flush()
