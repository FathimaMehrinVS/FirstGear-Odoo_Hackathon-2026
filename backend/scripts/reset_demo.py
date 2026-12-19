"""Explicit opt-in only. Run as a module from backend."""
import os
from sqlalchemy import text
from sqlalchemy.engine import make_url


def validate_target(url):
    if (os.getenv("APP_ENV") != "local" or url.get_backend_name() != "postgresql"
            or url.host != "127.0.0.1" or url.query
            or url.database not in {"firstgear_demo", "firstgear_test"}
            or os.getenv("FIRSTGEAR_RESET_CONFIRM") != url.database):
        raise RuntimeError("Refusing reset outside an explicitly confirmed local demo")


def reset():
    validate_target(make_url(os.environ["DATABASE_URL"]))
    from app.core.db import SessionLocal, engine
    from scripts.seed import populate
    validate_target(engine.url)
    with SessionLocal.begin() as db:
        name, local = db.execute(text(
            "SELECT current_database(), inet_server_addr() = '127.0.0.1'::inet")).one()
        if name != engine.url.database or not local:
            raise RuntimeError("Unexpected PostgreSQL target")
        db.execute(text("""
            TRUNCATE TABLE conversion_receipts, access_grants, traffic_fines, vehicle_events, licence_test_attempts,
            notifications, audit_logs, licence_applications, lesson_skill_ratings,
            game_answers, game_sessions, payments, invoice_items, invoices,
            lessons, instructor_absences, enrollments, enquiries, learner_documents,
            learners, instructors, practice_questions, skills, courses, vehicles,
            users RESTART IDENTITY
        """))
        populate(db)


if __name__ == "__main__":
    reset()
