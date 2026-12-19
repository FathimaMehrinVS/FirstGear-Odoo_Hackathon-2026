"""Check the shared registry and migration SQL without a running database."""

from io import StringIO
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine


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
