"""Check the shared registry and migration SQL without a running database."""

from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_training_models_registered():
    from app.models import metadata

    assert {"users", "instructors", "instructor_absences", "lessons",
            "skills", "lesson_skill_ratings"} <= metadata.tables.keys()


def test_postgres_extension_sql(monkeypatch):
    from app.core import db

    engine = create_engine("postgresql+psycopg://localhost/firstgear_test")
    monkeypatch.setattr(db, "engine", engine)
    output = StringIO()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"),
                    output_buffer=output)
    command.upgrade(config, "0001_enable_btree_gist", sql=True)
    assert output.getvalue().count("CREATE EXTENSION IF NOT EXISTS btree_gist") == 1


def test_conversion_handoff_migration_preserves_existing_receipts():
    path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0007_conversion_receipt_handoff.py"
    spec = spec_from_file_location("conversion_receipt_handoff", path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE licence_applications (id INTEGER PRIMARY KEY)")
            connection.exec_driver_sql("""CREATE TABLE conversion_receipts (
                enquiry_id INTEGER PRIMARY KEY, enrollment_id INTEGER NOT NULL UNIQUE,
                invoice_id INTEGER NOT NULL UNIQUE, request_key VARCHAR(100) NOT NULL UNIQUE)""")
            connection.exec_driver_sql("INSERT INTO conversion_receipts VALUES (1, 2, 3, 'old-key')")
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()
            columns = {row[1]: row for row in connection.exec_driver_sql(
                "PRAGMA table_info(conversion_receipts)")}
            assert columns["activation_state"][3] == 1
            assert connection.exec_driver_sql(
                "SELECT activation_state, licence_application_id FROM conversion_receipts WHERE enquiry_id=1"
            ).one() == ("pending", None)
            assert any(row[2] == "licence_applications" for row in connection.exec_driver_sql(
                "PRAGMA foreign_key_list(conversion_receipts)"))
            with Operations.context(MigrationContext.configure(connection)):
                migration.downgrade()
            assert "activation_state" not in {
                row[1] for row in connection.exec_driver_sql("PRAGMA table_info(conversion_receipts)")
            }
    finally:
        engine.dispose()


def test_instructor_availability_migration_adds_defaults_and_downgrades():
    path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0008_instructor_availability.py"
    spec = spec_from_file_location("instructor_availability", path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE instructors (id INTEGER PRIMARY KEY)")
            connection.exec_driver_sql("INSERT INTO instructors VALUES (1)")
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()
            columns = {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(instructors)")}
            assert {"weekly_availability", "availability_overrides", "availability_version"} <= columns
            assert connection.exec_driver_sql(
                "SELECT weekly_availability, availability_overrides, availability_version FROM instructors WHERE id=1"
            ).one() == ("[]", "[]", 0)
            with Operations.context(MigrationContext.configure(connection)):
                migration.downgrade()
            assert {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(instructors)")} == {"id"}
    finally:
        engine.dispose()
