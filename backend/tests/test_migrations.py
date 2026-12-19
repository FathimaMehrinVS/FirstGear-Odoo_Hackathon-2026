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
