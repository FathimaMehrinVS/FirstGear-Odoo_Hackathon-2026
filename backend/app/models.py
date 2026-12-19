"""Load each module's SQLAlchemy mappings before Alembic inspects metadata."""

from importlib import import_module
from pathlib import Path

from app.core.db import Base


def load_models():
    modules = Path(__file__).parent / "modules"
    for folder in sorted(modules.iterdir()):
        if not folder.name.isidentifier() or folder.name.startswith("_"):
            continue
        if (folder / "models.py").is_file() or (folder / "models" / "__init__.py").is_file():
            import_module(f"app.modules.{folder.name}.models")


load_models()
metadata = Base.metadata
