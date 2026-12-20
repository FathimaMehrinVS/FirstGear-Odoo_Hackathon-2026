# Member 3 action log

## Step 1a – Database migration setup

1. Reviewed the problem statement, pulled main at 81b78c8, and checked the ownership map and proposed dashboard design.
2. Verified a clean checkout and created the local branch `codex/m3-fleet-compliance`.
3. Created an ignored backend virtual environment, installed Alembic and psycopg, and drafted the environment example, model loader and migration configuration.
4. Fast-forwarded the local M3 branch from `origin/feature/m2-training` and verified both pointed to 6ac3a05.
5. Reviewed M2's integration checklist, settings, database, models, runtime and tests. Installed the backend requirements, aligning SQLAlchemy with M2's 2.0 series.
6. Updated Alembic to use M2's engine and shared Base. Added the generic revision template and a first revision enabling btree_gist on PostgreSQL. Downgrade preserves the potentially shared extension.
7. Added registry and offline SQL tests. All 23 backend tests passed with one Starlette test client deprecation warning. The dependency check passed.
8. Generated, applied and reversed a sample table migration in a temporary SQLite database using a copy of the migration directory. Verified creation and removal. No shared database was changed.
9. Created these logs and checked the local changes. No commit or push.

Live PostgreSQL verification and the application schema remain pending. Lessons reference learners and enrollments from M1 and vehicles from M3.

## Step 1b – Vehicle model for M2 scheduling

1. Checked the branch, M2 scheduling queries, lesson foreign key, shared timestamps and test setup.
2. Added the Vehicle model and revision 0002. Scheduling reads id, vehicle_type, status and deleted_at. Cars and scooters default to active. Maintenance, breakdown, retirement and soft deletion exclude vehicles from booking. M2 calculates availability for each time slot.
3. Added unique registration numbers. The ORM removes whitespace and hyphens and converts letters to uppercase so formatting differences do not create duplicate vehicles.
4. Tested the migration in memory and inspected the PostgreSQL upgrade SQL offline. The first run passed 27 tests and exposed a SQLite fixture issue when copying PostgreSQL constraints.
5. Switched the test to M2's original table definitions with temporary learner and enrollment references. Verified migration rollback, invalid values, vehicle filtering, overlapping lessons, rescheduling and adjacent slots. All 28 tests passed with the existing Starlette warning.
6. Updated both logs and checked Git status. No M2 files changed. No staging, commit or push.

The vehicle model now resolves the lesson vehicle reference. Live PostgreSQL testing and the full lesson migration with M1's tables remain pending.

## Step 1c – Local commit history

1. Checked the M3 branch, starting commit 6ac3a05, empty staging area and 12 pending files.
2. Grouped the existing settings, migration setup, models, tests and documentation into 20 local commits at the user's request. The file guide includes all 12 files.
3. Kept the work local on `codex/m3-fleet-compliance`. No push was requested.

## Step 2a – Vehicle management API

1. Reviewed the M2 router discovery, roles, database sessions, error handlers and scheduling handoff. Kept changes within M3 files.
2. Shared registration normalization between the model and API, then added validation for vehicle type, registration, status and partial edits. No schema change was needed.
3. Added seven operations under `/v1/vehicles`. Owners can register, edit and soft-delete vehicles. Owners and staff can list, view, update status and check availability. This is the initial fleet access policy.
4. Added the proposed `find_free_vehicles(db, vehicle_type, start, end, exclude_lesson_id=None)` service. It checks active, undeleted vehicles against scheduled and completed lessons. Adjacent slots are allowed. The exclusion is for rescheduling. A lookup does not reserve a vehicle.
5. Blocked type changes, retirement and removal for vehicles with scheduled lessons. Maintenance and breakdown updates remain possible. Existing bookings still need separate reassignment.
6. Tested the API through FastAPI with SQLite and a temporary lesson table. All 31 backend tests passed with the existing Starlette test client warning. Verified all seven operations in OpenAPI. Updated both M3 logs and checked local changes.

The availability endpoint returns HTTP 503 until the lessons table exists. M2 still uses its own booking checks. Live PostgreSQL concurrency and automatic breakdown reassignment remain pending.

## Team documentation review after Step 2a

1. Checked the six pending M3 files and fetched the remote branches. M2 advanced from 6ac3a05 to 9fe3466 with four documentation additions.
2. Merged origin/feature/m2-training locally with --no-commit. Git staged the four incoming documents without conflicts. The M3 API work remains outside the staging area. The merge is pending a commit.
3. Read all three member checklists, M2's training guides and M1's front-office notes directly from origin/feature/m1-front-office. Reviewed the execution plan's fleet schema and API sections. M1's branch was not merged.
4. Compared M3's current API with the plan. Resolve registration_number versus registration_no, maintenance versus in_service, staff write permissions and the additional vehicle details and expiry fields before extending the fleet API.
5. Updated the file guide and verified the merge contents. No application changes, commit or push during the review.

## Step 2b – Align the vehicle contract with the M3 checklist

1. Compared the execution plan's fleet schema and permissions with the vehicle model, router, M2 availability rules and M3 checklist.
2. Added revision 0003 without changing earlier revisions. Renamed registration_number to registration_no, mapped maintenance to in_service and used the registration as the initial display name for existing vehicles. The upgrade stops before changing records with registrations over 15 characters. Downgrading removes the new detail fields.
3. Added display name, model, dual controls, odometer, insurance, PUC, fitness and service dates. New registrations require display_name, registration_no and vehicle_type. Owners and staff can register and edit vehicles including status through PATCH. Soft deletion remains owner-only.
4. Added due_flags keyed by date field in vehicle responses. School-local dates overdue or due within 7 days are red, 8–14 days amber, later dates green and missing dates null. These flags do not change scheduling eligibility.
5. Updated tests and ran the backend suite. All 32 passed. Inspected offline PostgreSQL SQL and added coverage for existing rows, rollback, oversized plates and negative odometers. All 35 passed on the final run with the existing Starlette warning.
6. Updated both logs and checked the pending merge. No live database migration, staging, commit or push in this step.

## Step 3 – Shared database infrastructure

1. Reviewed M3 checklist, all M1/M2 models and seeds, the M1 licensing call sites, the current vehicle schema and branch status. Preserved an existing one-space formatting edit in this log's companion file.
2. Added M3 fleet event, fine, licensing, notification and audit models. Registered them with shared model discovery.
3. Generated shared schema migration 0004 after prior migrations. Added the invoice sequence manually and reviewed the licence generated date and all three M2 overlap constraints.
4. Set up isolated PostgreSQL 17 under the ignored backend environment because Docker Desktop was unavailable. Upgrade, downgrade to base, upgrade again and Alembic drift check all succeeded.
5. Added rollback-based SQLite fixtures, API/auth overrides and learner, enrollment, vehicle and instructor factories. Existing suite passed 38 tests.
6. Added the idempotent fleet master seed and 18 demo vehicles (12 cars and 6 scooters), shared seed runner, and local-only reset guard. Added a fleet seed idempotency test.
7. First test collection found the seed scripts are executed from backend/scripts rather than imported as app.scripts. Adjusted imports to that established layout. All 39 backend tests now pass with the existing Starlette warning.
8. Connected to the database configured in .env without printing its URL or credentials. Applied Alembic migrations to head. Verified revision 0004_shared_schema, all 13 checked M1/M2/M3 tables, invoice_no_seq and the three lesson exclusion constraints.

## Landing page removal

1. Removed the landing page component, styles, image asset and root route at the user's request.

## Seed runner import fix

1. Reproduced the reported `ModuleNotFoundError` from `python -m scripts.seed`. Sibling scripts were imported as top-level modules.
2. Changed imports to `scripts.seed_*`, which works when the runner is launched as a module from backend.
3. Verified the runner imports without connecting to the database and the fleet seed test passes. Did not execute seeding against Supabase.

## P0.1 – Secure enquiry edits

1. Limited PATCH schema to declared contact, follow-up and lost fields and reject unexpected keys.
2. Restricted direct status updates to contacted and lost. Trial scheduling and instructor completion remain responsible for their own transitions. Lost requires a non-blank reason.
3. Removed the staff "Mark done" action from the enquiry page. It now shows that a scheduled trial is awaiting the instructor outcome.
4. Added CRM update tests for valid edits, forbidden transitions, lost reason validation and extra fields. Focused CRM and training integration tests passed (12). Frontend production build passed.

## P0 – Reliable trial completion and conversion

1. Limited enquiry PATCH edits to contact details, follow-up date, notes and lost fields; guarded the service against bypassing the request schema.
2. Kept direct trial/conversion status changes blocked with HTTP 409 and required conversion to find the enquiry's linked trial lesson in `completed` state.
3. Added a scheduling service guard so instructors cannot cancel lessons; only office roles and the owning learner may cancel. Added tests for cancellation and completion attempts by a different instructor.
4. Added negative conversion tests for missing, scheduled, cancelled and no-show trial lessons. Focused backend tests passed: 56 passed, with one existing Starlette deprecation warning. The system Python lacked pytest; the backend virtual environment was used. No commit or push was made.

### P0.2 – Atomic conversion handoff

1. Connected CRM conversion to the shared `activate_and_enroll` service and made the CRM service commit enrollment, invoice, receipt and enquiry status in one transaction.
2. Extended the unique per-enquiry conversion receipt with licence application ID and the activation state captured at conversion. Retries return the receipt's original IDs and activation state, even if the learner later gains another enrollment or activates their account.
3. Added Alembic revision `0007_conversion_receipt_handoff`; it was tested on SQLite and was not applied to Supabase.
4. Added integration coverage for invoice-failure rollback, successful retry, and replay after another enrollment exists. Focused conversion, migration and handoff tests passed: 27 passed, with one existing Starlette deprecation warning.

## P1.3 – Trial cancellation, no-show and retry

1. Routed trial cancellation through the scheduling service despite trials having no enrollment. Cancellation and assigned-instructor no-show return the enquiry to contacted while retaining the original lesson row.
2. Required an `Idempotency-Key` header for trial booking and stored a namespaced digest for each attempt. Replaying a still-scheduled attempt returns the same lesson; a closed attempt requires a new key.
3. Added coverage for same-key replay, repeated cancellation conflict, retry after cancellation and no-show, preserved historical lesson statuses, and absence of enrollment/invoice charges. Focused CRM, scheduling, integration, conversion and migration tests passed: 60 passed with one existing Starlette deprecation warning.

## P1.4 – Shared resource allocation

1. Added one `scheduling.allocate` path for availability previews, trial booking, regular bookings, rescheduling and absence replacement. It checks instructor qualification/shift/absence, vehicle type/status/overlap, learner overlap, school hours and old-slot exclusion.
2. Made instructor and vehicle selections optional for bookings and reschedules; ordered instructor preferences rank eligible choices first, with deterministic IDs breaking ties. Explicit resource selections remain validated.
3. Verified conflict, preference fallback, deterministic tie, eligibility and reschedule old-slot behavior. Focused backend suite passed: 61 passed with one existing Starlette deprecation warning.

## Safe main sync

1. Fetched the latest `origin/main` without changing the worktree. It contained 27 incoming commits; local `main` had one local commit.
2. Created recovery branch `backup/main-before-safe-pull` at the pre-sync local `main` commit.
3. Prepared a no-commit merge of `origin/main` into `main`. Resolved the seed runner conflict by retaining the incoming package-based imports and guarded role-seeding implementation, which also fixes module execution imports.
4. Finalized the staged integration as merge commit `1900541` after the user asked to resolve the non-fast-forward push rejection. Kept the local enquiry-security commit and all 27 fetched `origin/main` commits.
5. Pushed `main` successfully to `origin` and verified that local `HEAD` matches `origin/main` with a clean worktree. No tests were run during this Git synchronization.

## Step 2c – Five local commits

1. Verified that the pending M2 merge staged only the team checklists and execution plan. Reran the backend suite with SQLite. All 35 tests passed with the existing Starlette warning.
2. Grouped the work into five commits covering the documentation merge, vehicle schema and migration tests, availability service, API and endpoint tests, and M3 documentation. Kept the branch local.

## Team branch integration

1. Fetched all branches. M3 already included main (81b78c8). M2 (0360467) included M1 (5827970), so merging M2 brought in both members' work without conflicts.
2. Installed frontend dependencies from the lockfile and built the production frontend successfully.
3. The first SQLite run passed 35 tests and found two setup errors. Updated the training integration fixture on M3 to supply the required vehicle registration and display name when using the full fleet schema.
4. Reran the backend suite. All 37 tests passed with the existing Starlette warning. Checked for conflicts and untracked files.
5. Targeted only origin/feature/m3-fleet-compliance for publication from the local codex/m3-fleet-compliance branch.
6. Published e8476f9 and verified the remote. M2 had advanced to 6332da8 during testing. Fetched and merged the instructor panel and training seed changes without conflicts. All 38 backend tests passed with the same warning and the production frontend build passed again.

## M1 checklist – P1.5 weekly instructor availability

1. Added weekly availability windows, breaks, dated open/closed overrides and an optimistic version to instructor profiles. Added instructor-only GET/PUT `/v1/instructors/me/availability`; changes validate unique days/dates, school hours, contained breaks and non-overlap, and cannot remove coverage from a future scheduled lesson.
2. Added Alembic revision `0008_instructor_availability` after `0007_conversion_receipt_handoff`. It supplies empty JSON defaults and version 0 for existing instructor rows. The migration test upgrades and downgrades SQLite; it has not been run against Supabase.
3. Integrated availability into the shared allocator for previews, trials, bookings, moves and replacement. Missing weekly days still use the legacy shift. Instructor rows are locked in stable ID order during allocation to coordinate booking with availability edits.
4. Added API, validation, stale-version, booking conflict and migration tests. Focused availability, migration and scheduling tests passed: 43 passed with one existing Starlette deprecation warning.
5. Added holiday override and 06:00/20:00 boundary coverage. Added a PostgreSQL-only concurrent absence/breakdown scenario to `backend/tests/training_postgres.py`; it requires the explicitly isolated local cluster on port 55483 and has not been run here.

## M1 checklist – P1.6 absence and breakdown recovery

1. Added one scheduling `reassign` service for instructor absences and vehicle breakdowns. It locks impacted future scheduled lessons, allocates only currently eligible resources, excludes the original lesson from overlap checks and retains completed lesson feedback and history.
2. Kept unresolved lessons scheduled and flagged with `needs_attention`; the result returns `reassigned` and `needs_attention` lesson IDs. Reassignment notifications are recorded in the same transaction when the notification table is installed.
3. Removed the fleet recovery fallback that used the deleted `choices` API. Repeated status events do not reprocess an unchanged vehicle status. Existing tests cover absence plus breakdown, no substitute, repeated breakdown status, preservation of completed feedback, and unchanged instructor-hour reports.

## M1 checklist – P2.7 lesson summaries and outcome events

1. Lesson summaries and mutation responses now include instructor and vehicle display labels alongside IDs, after existing role and assignment scoping has selected the authorized lesson rows.
2. Instructor completion and no-show write deduplicated learner notifications in the same transaction as lesson status and skill feedback. Existing assigned-instructor, start-time, skill type and duplicate-transition guards remain active.
3. Added integration tests for labels, completion/no-show events and duplicate completion. The full SQLite backend suite passed: 112 passed with one existing Starlette deprecation warning. The frontend production build (`tsc -b && vite build`) passed. The PostgreSQL concurrency scenario remains unrun because the configured database did not match the dedicated local test cluster guard (127.0.0.1:55483, APP_ENV=test).

## Demo password alignment

1. Confirmed bcrypt salts are expected to be random per hash; bcrypt verification should remain deterministic for the same password and stored hash. A random salt does not explain intermittent login results by itself.
2. Added `backend/scripts/demo_credentials.py` as the default for regular local demo seeds: `First Gear-123`. Applied it to owner/staff/learner role seeds and training instructor seeds. The guarded synthetic workflow seed keeps its explicit FIRSTGEAR_DEMO_PASSWORD requirement; set that variable to the same fixed password when seeding those synthetic accounts.
3. Updated demo and testing guidance. Added tests for the fixed default, the isolated override, and preserving an existing password hash during idempotent reseeding.
4. The current Supabase dataset was seeded earlier with `preview123`; the seeds intentionally do not change existing account passwords. The user must update those demo account hashes in Supabase before the new password works on existing records. No Supabase changes, commits or pushes were made in this step.
5. Focused training and workflow seed tests passed before the latest main sync (7 tests) and again after restoring changes on the updated main (10 tests), with one existing Starlette deprecation warning.

## Vercel and Render deployment preparation

1. Added Vercel static output and SPA fallback configuration in `frontend/vercel.json`; API base URL remains a Vercel environment variable so the Render origin is not hard-coded.
2. Added `docs/deployment.md` with Render service commands, required production variables, Vercel settings and database preflight steps. No production migration or seed was run.
3. Pulled the latest 16 commits from `origin/main`, including parking practice functionality and migration `0010_parking_attempts`. Updated the deployment guide to the new Alembic head. No test suite was run at the user's request; no database seed or migration was run.

## Instructor attendance – backend foundation

1. Added a daily attendance table with one present/absent status per instructor and school date. Instructor self-service is restricted to recording the current date; staff can read the roster for a selected date.
2. Kept the absence scheduling API separate from daily attendance. The staff roster UI no longer offers a status/absence recording control; instructors will record their own daily status on the instructor portal.
3. Added Alembic revision `0012_instructor_attendance` after the main branch's `0011_merge_enquiry_and_parking` revision. It has not been applied to Supabase. No tests or migrations were run in this step.
4. Added an instructor-only My attendance page and read-only attendance status to the training operations instructor list. Staff roster shows Present, Absent or Not recorded for the selected schedule date.
5. Added a bounded instructor-owned attendance history endpoint for calendar month views.
6. Reworked the instructor navigation into My Day and Attendance tabs. Attendance includes Mark Attendance for today and a month calendar with green present days and red absent days; prior dates are view-only.
7. Registered `/m/attendance` in the main `App.tsx` router after finding the tab destination was not registered there. Added Attendance to the instructor mobile navigation as well.
