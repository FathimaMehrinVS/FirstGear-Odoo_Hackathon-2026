"""Seed demo masters and histories in one transaction."""
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from scripts.seed_front_office import seed_history as seed_front_office_history
from scripts.seed_front_office import seed_master as seed_front_office_master
from scripts.seed_fleet import seed_master as seed_fleet_master
from scripts.seed_training import seed_master as seed_training_master


def seed_all():
    with SessionLocal() as db:
        seed_training_master(db)
        seed_front_office_master(db)
        seed_fleet_master(db)
        db.flush()
        # History producers receive one shared session and cannot commit independently.
        seed_front_office_history(db)
        db.commit()


if __name__ == "__main__":
    seed_all()
