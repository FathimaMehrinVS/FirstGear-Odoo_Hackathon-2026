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
| `backend/app/modules/crm/schemas.py` | Defines enquiry request and response shapes; enquiry PATCH accepts contact, follow-up and lost fields only. |
| `backend/app/modules/crm/service.py` | Applies enquiry transitions, books trials and requires the linked trial lesson to be completed before conversion. |
| `backend/app/modules/crm/router.py` | Exposes CRM routes; trial booking requires an idempotency key for each attempt. |
| `backend/app/modules/enrollment/models.py` | Defines enrollments and the unique per-enquiry conversion receipt that preserves original handoff IDs and activation state. |
| `backend/app/modules/enrollment/service.py` | Provides shared enrollment and activation handoff logic used by CRM conversion. |
| `backend/alembic/versions/0007_conversion_receipt_handoff.py` | Adds licence application and activation-state fields to conversion receipts for stable retries. |
| `backend/tests/test_migrations.py` | Verifies conversion receipt migration upgrade and downgrade while preserving existing receipt rows. |
| `backend/app/modules/scheduling/service.py` | Owns shared resource allocation, availability, booking, rescheduling, absence replacement, instructor completion and cancellation permissions. |
| `backend/tests/test_scheduling.py` | Exercises scheduling rules and ensures a different instructor cannot cancel or complete another instructor's lesson. |
| `backend/app/modules/instructors/service.py` | Validates and saves each instructor's weekly windows, breaks and dated overrides; checks lesson coverage while honoring legacy shift fallback. |
| `backend/app/modules/instructors/router.py` | Exposes GET/PUT `/v1/instructors/me/availability`, scoped to the signed-in instructor. |
| `backend/app/modules/instructors/models.py` | Stores weekly availability JSON, dated overrides and optimistic version on each instructor profile. |
| `backend/alembic/versions/0008_instructor_availability.py` | Adds instructor availability fields with safe defaults for existing profiles. |
| `backend/tests/test_instructor_availability.py` | Covers self-service access, invalid ranges, stale versions and protection of existing bookings. |
| `backend/app/modules/scheduling/service.py` | Also owns the locked, shared reassign service, checks instructor availability in allocation, adds lesson display labels and records completion/no-show events. |
| `backend/app/modules/fleet/recovery.py` | Sends vehicle breakdown recovery through the shared scheduling reassign service. |
| `backend/tests/test_lesson_summaries.py` | Checks authorized lesson labels and same-transaction completion/no-show notifications. |
| `backend/tests/training_postgres.py` | Runs concurrency and PostgreSQL exclusion-constraint acceptance checks on a dedicated local test cluster; it includes the concurrent absence/breakdown recovery scenario. |
| `backend/tests/test_migrations.py` | Also checks the instructor availability schema upgrade, defaults and downgrade. |
| `backend/scripts/demo_credentials.py` | Supplies the default First Gear demo password to regular local seed scripts and validates environment overrides. The guarded synthetic workflow seed keeps its explicit environment-password requirement. |
| `backend/scripts/seed_training.py` | Seeds missing instructor profiles and training skills, using the shared demo password only when creating new accounts. |
| `backend/scripts/seed_workflow_test_data.py` | Plans and applies synthetic workflow demo rows; new accounts use the shared demo password and existing hashes are preserved. |
| `backend/tests/test_training_seed.py` | Verifies the shared default password, isolated override, seed idempotency and preservation of existing account hashes. |
| `backend/tests/test_workflow_seed.py` | Verifies synthetic workflow seed idempotency, demo login, account-password preservation and remote-write guards. |
| `frontend/vercel.json` | Configures Vercel's Vite build output and SPA fallback; the API origin is supplied through a Vercel environment variable. |
| `docs/deployment.md` | Lists the Vercel and Render setup, production environment variables and migration/traffic preflight. |
| `docs/testing/API_TEST_PAYLOADS.md` | Provides Swagger login and request examples, including the new seed default and legacy Supabase password note. |
| `frontend/src/modules/front-office/pages/enquiries-page.tsx` | Lists and manages front-office enquiries; trial completion is shown as awaiting the instructor instead of offering a staff completion action. |
| `docs/action-log.md` | Records M3 work, verification results and pending integration tasks. |
| `docs/file-purpose.md` | Explains each M3 file for later reference. |
| `docs/action-log.md` | Records completed work, test results and main synchronization history. |

## Instructor attendance

| File | Purpose |
| --- | --- |
| `backend/app/modules/instructors/models.py` | Stores daily instructor attendance separately from scheduling leave. |
| `backend/app/modules/instructors/service.py` | Resolves an instructor's own daily status, records it, and returns the staff attendance roster. |
| `backend/app/modules/instructors/router.py` | Exposes instructor self-attendance and month-bounded history endpoints plus read-only staff attendance. |
| `backend/alembic/versions/0012_instructor_attendance.py` | Creates the unique daily attendance table and status constraints. Not yet applied to any database. |
| `frontend/src/modules/training/InstructorAttendance.tsx` | Lets an instructor record or update their own present/absent status for today. |
| `frontend/src/modules/training/instructor-attendance.css` | Styles the instructor attendance page and status badges. |
| `frontend/src/modules/training/InstructorTabs.tsx` | Provides shared My Day and Attendance navigation for the instructor portal. |
| `frontend/src/modules/training/instructor-tabs.css` | Styles the instructor portal tabs. |
| `frontend/src/App.tsx` | Registers the instructor attendance route and exposes it in the mobile navigation. |
| `frontend/src/modules/training/InstructorPanel.tsx` | Shows daily attendance read-only in the staff instructor roster and keeps instructor registration for owners. |
| `frontend/src/modules/training/routes.tsx` | Adds the instructor-only `/m/attendance` route. |
| `frontend/src/modules/training/Training.tsx` | Adds the shared instructor tabs above the My Day view. |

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
