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
| `backend/app/modules/fleet/models.py` | Defines vehicle identity, model, dual controls, service status, odometer and renewal dates. Shares plate normalization with the API. |
| `backend/app/modules/fleet/router.py` | Defines seven vehicle operations, owner and staff permissions, edit validation and per-date due flags. |
| `backend/app/modules/fleet/service.py` | Loads vehicle records, checks scheduled assignments and finds available vehicles for a time interval. |
| `backend/tests/test_fleet_api.py` | Tests access control, registration, paper and service dates, flag boundaries, filters, pagination, soft deletion and scheduling conflicts. |
| `backend/alembic/versions/0003_vehicle_details.py` | Migrates existing registrations and service status, initializes display names and adds vehicle details and due dates. |
| `backend/alembic/versions/0002_create_vehicles.py` | Creates the vehicles table with primary key, unique registration and validation constraints. Downgrade drops the table. |
| `backend/tests/test_fleet_vehicles.py` | Tests vehicle upgrades and rollback with existing data, database constraints and M2 scheduling compatibility in SQLite. |
| `backend/tests/test_training_integration.py` | Incoming M2 integration tests for trials, billing and enrollment selection. The sample vehicle now supports the full M3 schema as well as the standalone scheduling fixture. |
| `backend/app/modules/fleet/models.py` | Also defines vehicle events and traffic fines. |
| `backend/app/modules/licensing/models.py` | Defines licence applications, generated DL eligibility dates and test attempts. |
| `backend/app/modules/notifications/models.py` | Defines deduplicated notifications and read status. |
| `backend/app/modules/reports/models.py` | Defines the audit log record. |
| `backend/alembic/versions/0004_shared_schema.py` | Creates the M1, M2 and M3 application schema after the fleet migrations, including lesson exclusion constraints, the licence eligibility column and invoice sequence. Applied to the configured .env database at revision 0004_shared_schema. |
| `backend/tests/conftest.py` | Supplies shared SQLite fixtures, rollback per test, authenticated client and factories for key records. |
| `backend/scripts/seed.py` | Runs training, front-office and fleet master seeds followed by the front-office demo history in one transaction. Import sibling scripts through the scripts package when launched with `python -m scripts.seed`. |
| `backend/scripts/seed_fleet.py` | Seeds fleet demo records from the vehicle JSON file without duplicating existing registration numbers. |
| `backend/scripts/seed_data/vehicles.json` | Provides 12 demo cars and 6 scooters with sample papers and service dates. |
| `backend/scripts/reset_demo.py` | Truncates demo tables and reseeds only when `APP_ENV=local`. |
| `backend/tests/test_seed_fleet.py` | Checks fleet seed counts and repeat-run idempotency. |
| `backend/tests/test_crm_updates.py` | Covers the allowed enquiry PATCH fields, lost reason requirement, and protected trial/completion/conversion transitions. |
| `docs/action-log.md` | Records M3 work, verification results and pending integration tasks. |
| `docs/file-purpose.md` | Explains each M3 file for later reference. |
| `docs/action-log.md` | Includes the safe main sync record, its recovery branch, the resolved seed runner conflict and the pending uncommitted merge state. |

The ignored `backend/.venv/` directory contains local Python dependencies. Temporary migration test files are removed after the check.

## Team references received from M2

M2's `backend/scripts/seed_training.py` supplies demo instructors and skills for the shared seed runner. `backend/tests/test_training_seed.py` checks repeated seeding. `frontend/src/modules/training/InstructorPanel.tsx` manages instructors and absences on the schedule.

| File | Purpose |
| --- | --- |
| [Audit](final-integration/AUDIT.md) | Current findings and API inventory |
| [Shared contracts](final-integration/SHARED_CONTRACTS.md) | Proposed ownership and transaction boundaries |
| [Member 1](final-integration/MEMBER_1_STAFF_INSTRUCTOR.md) | Staff and instructor backend |
| [Member 2](final-integration/MEMBER_2_LEARNER_OWNER.md) | Learner and owner backend |
| [Member 3](final-integration/MEMBER_3_FRONTEND.md) | All four frontend portals |
| [Integration and testing](final-integration/INTEGRATION_AND_TESTING.md) | Merge order and browser acceptance scenarios |
| `docs/FirstGear DSMS — 15-hour hackathon execution plan.pdf` | Provides proposed schemas, API contracts, demo scenarios and milestones. Use the team ownership map and member checklists for current assignments. |
