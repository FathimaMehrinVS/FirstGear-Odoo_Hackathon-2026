# Member 3 file guide

Paths are relative to the repository root.

| File | Purpose |
| --- | --- |
| `.env.example` | Lists M2 runtime settings. Replace database credentials and supply a private JWT secret of at least 32 characters in a local .env file. |
| `backend/alembic.ini` | Locates migration scripts and the backend import path. |
| `backend/alembic/env.py` | Connects Alembic to M2's engine and shared metadata for online migrations and offline SQL generation. |
| `backend/alembic/script.py.mako` | Provides Alembic's standard template for new migration files. |
| `backend/alembic/versions/0001_enable_btree_gist.py` | Enables PostgreSQL support for equality comparisons in lesson overlap constraints. Creates no application tables. |
| `backend/app/models.py` | Imports module models and exposes shared SQLAlchemy metadata. |
| `backend/tests/test_migrations.py` | Checks registration of M2's six tables and PostgreSQL extension SQL. |
| `backend/app/modules/fleet/models.py` | Defines Vehicle, normalizes registration numbers and stores the type, status and timestamps used for fleet management and scheduling. |
| `backend/alembic/versions/0002_create_vehicles.py` | Creates the vehicles table with primary key, unique registration and validation constraints. Downgrade drops the table. |
| `backend/tests/test_fleet_vehicles.py` | Exercises the migrated table in SQLite and checks how M2 selects vehicles for lessons and rescheduling. |
| `docs/action-log.md` | Records M3 work, verification results and pending integration tasks. |
| `docs/file-purpose.md` | Explains each M3 file for later reference. |

The ignored `backend/.venv/` directory contains local Python dependencies. Temporary migration test files are removed after the check.
