"""Idempotent demo fleet master data."""
import json
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.modules.fleet.models import Vehicle

DATA = Path(__file__).resolve().parent / "seed_data" / "vehicles.json"


def seed_master(db: Session | None = None):
    vehicles = json.loads(DATA.read_text(encoding="utf-8"))
    if db is None:
        with SessionLocal() as session:
            seed_master(session)
            session.commit()
        return
    for data in vehicles:
        data = dict(data)
        for field in ("insurance_expires_on", "puc_expires_on", "fitness_expires_on",
                      "next_service_due_on"):
            if data.get(field):
                data[field] = date.fromisoformat(data[field])
        row = db.scalar(select(Vehicle).where(Vehicle.registration_no == data["registration_no"]))
        if row is None:
            db.add(Vehicle(**data))
    db.flush()
