"""Delete and reseed local demo records only."""
import os
import sys

if os.getenv("APP_ENV") != "local":
    raise SystemExit("Refusing reset. Set APP_ENV=local for an isolated demo database.")

from sqlalchemy import text

from app.core.db import SessionLocal
from app.scripts.seed import seed_all


def reset():
    with SessionLocal.begin() as db:
        db.execute(text("""
            TRUNCATE TABLE traffic_fines, vehicle_events, licence_test_attempts,
            notifications, audit_logs, licence_applications, lesson_skill_ratings,
            game_answers, game_sessions, payments, invoice_items, invoices,
            lessons, instructor_absences, enrollments, enquiries, learner_documents,
            learners, instructors, practice_questions, skills, courses, vehicles,
            users RESTART IDENTITY CASCADE
        """))
    seed_all()


if __name__ == "__main__":
    reset()
