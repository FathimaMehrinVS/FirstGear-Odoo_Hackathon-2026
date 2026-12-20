# Integration verification • 19 December 2026

## RAG-style assistant grounding • 19 December 2026

Latest assistant check: local configuration reports Groq enabled with a key present (the key is not printed). Live NLP checks classified learner package balance, learner fees, instructor lessons today, and Staff enquiries into the expected topics. A separate live generation check returned a synthetic schedule time from the supplied context. No actual learner, instructor, or Supabase data was sent in those direct provider checks.

The implementation first selects a role-allowed topic, then retrieves a short answer/context using the authenticated role's database scope. Groq receives only that context and the sanitized question to phrase a response. If generation is unavailable, the server keeps the database-derived answer. Focused isolated tests: 8 passed; full backend suite: 134 passed, 1 existing Starlette/httpx warning. These tests use isolated fixtures, so they do not prove a live authenticated Supabase request or browser flow.

## Assistant role and safe seed review • 19 December 2026

The assistant regression tests now exercise all four roles. They send prompts asking to delete an account and change invoice payments, then verify no database counts change and the response contains no record-changing action. Missing and invalid bearer tokens are rejected. Learners and instructors receive only their own schedule scope; staff and owners use office-wide topics. These are API/service checks; only the owner dashboard and its assistant response were visually inspected in the browser in this run.

The workflow seed script now supports eight learner accounts and enrollments, four demo instructors with varied shifts, twelve enquiries, six linked trial bookings (two completed), twenty regular lessons, assessments, partial payments, instructor absence/reassignment, and up to three licence applications plus one pending DL test when the reference course and fleet permit it. It requires `FIRSTGEAR_DEMO_PASSWORD` (12–72 UTF-8 bytes) to create accounts; no shared default password is embedded. Existing accounts/passwords, course configuration, and existing invoices are not modified. Seed application runs in one database transaction and rolls back on exceptions. Idempotency keys and synthetic identity checks prevent duplicate inserts.

Remote writes remain opt-in and were not run. `--apply-supabase` requires an exact direct Supabase project reference, a successful dry-run receipt with the matching SHA-256 and current insert plan, the `--authorize-supabase-seed` flag, and `FIRSTGEAR_ALLOW_SUPABASE_SEED=I_APPROVE_INSERT_ONLY`. The receipt contains synthetic IDs/counts only. The configured Supabase dry run could not be executed in the current sandbox: Python dependency loading failed with an access-denied error before the database connection; no shared writes were attempted. Run the read-only dry run from a working backend environment and review every proposed table/count before considering remote authorization.

The isolated PostgreSQL seed review previously completed on a disposable local cluster: migrations and Alembic check passed; first seed transaction inserted the planned synthetic set; a second plan proposed zero duplicate inserts; isolated PostgreSQL concurrency checks passed for instructor, learner and vehicle conflicts. The current sandbox cannot freshly rerun Python tests because the virtual environment's compiled `_pydantic_core` dependency is denied access. This is an environment limitation, not a passing test result for this invocation.

The currently running preview responds at `http://127.0.0.1:8023/health` and `http://127.0.0.1:5183/login`. The Vite shell and FastAPI health returned HTTP 200. Frontend TypeScript compilation passed with the installed Node runtime. Full Vite build and fresh backend suite were not runnable in this sandbox because process execution / compiled Python dependencies are access-denied. Do not treat the running preview as Supabase-backed; it uses a disposable local PostgreSQL database.

## Reproduce from the repository root

Use an installed backend virtual environment and frontend dependencies. The first block uses a dummy database setting. The tests supply their own SQLite fixtures.

```powershell
Push-Location backend
$env:APP_ENV='test'
$env:DATABASE_URL='postgresql://localhost/unused'
$env:JWT_SECRET=[guid]::NewGuid().ToString('N')
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location
Push-Location frontend
npm.cmd run build
Pop-Location
```

## Local PostgreSQL preview

These instructions reuse the **temporary fixtures on this computer only**. They require the ignored auditdir pointer, local PostgreSQL 18 data directory and private URL file. If missing, stop. A fresh checkout needs its own isolated cluster, migrations, seed run and linked demo roles. Never fall back to a shared URL. From the root in terminal one, after stopping any previous preview API, run

```powershell
Set-Location backend
$dir=Get-Content .venv/auditdir -ErrorAction Stop
$env:DATABASE_URL=Get-Content "$dir/url" -ErrorAction Stop
if ($env:DATABASE_URL -notmatch '^postgresql://fg:[a-f0-9]+@127\.0\.0\.1:55483/postgres$') { throw 'Wrong database' }
$env:DATABASE_URL=$env:DATABASE_URL.Replace('/postgres','/demo_e395d6b')
$pg='C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe'
& $pg status -D "$dir/db"
if ($LASTEXITCODE -eq 3) { & $pg start -D "$dir/db" -l "$dir/log" -o "-p 55483 -h 127.0.0.1" }
if ($LASTEXITCODE) { throw 'Check private cluster' }
$env:APP_ENV='test'
$env:JWT_SECRET=[guid]::NewGuid().ToString('N')
$env:CORS_ORIGINS='http://127.0.0.1:5183'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8023 --no-access-log
```

In terminal two from the root run

```powershell
Set-Location frontend
$env:VITE_API_BASE_URL='http://127.0.0.1:8023/v1'
npm.cmd run dev -- --host 127.0.0.1 --port 5183 --strictPort
```

Open http://127.0.0.1:5183/login and http://127.0.0.1:8023/docs. Sign in again after restarting because the signing key changes. Existing fixtures use fixed calendar dates. For model-only concurrency checks after stopping the API in terminal one, keep the guarded test environment, set $env:FIRSTGEAR_DEMO_PASSWORD=[guid]::NewGuid().ToString('N') and run `.\.venv\Scripts\python.exe -m tests.training_postgres`. Requires btree_gist and permission to create a new schema. Each run leaves a separate schema inside the disposable cluster.

## Evidence and limits

- SQLite covers enquiry with pickup, unenrolled trial, instructor completion, conversion, invoice, partial payment, retry, overpayment, scoped picker, extra reversal, refresher and failed billing rollback. Scheduling checks include three shifts, unavailable resources, overlaps, stale moves, repeat cancellation, 179/180/181-minute boundaries, substitute or manual attention, progress trends and assistant isolation. These are API and service checks with fixtures.
- Assistant role regression: status suggestions are different for learners, instructors and office roles. Learner “My upcoming classes” returns only their own future scheduled lessons; an unrelated learner receives no lesson details. The office and instructor routes are kept in their own scopes.
- PostgreSQL 18 model schema passed races with separate sessions for instructor, learner and vehicle. Each yielded one 200, one 409 and one booking. Three direct overlapping inserts failed and adjacent slots succeeded. Alembic alone cannot reproduce this yet. Configured Supabase timed out and health returned 503. No shared writes.
- Running both modules' master seeds and front-office history twice left four courses, ten instructor accounts and profiles, ten skills, four learners, two enquiries, three enrollments and invoices each, one payment, 40 questions and zero vehicles or lessons. Four role accounts, twelve cars, six scooters and three lessons were added separately for the private preview.
- TypeScript and Vite passed with 1,720 modules. HTTP returned 200 for the shell, health, docs, schema, all four logins, profile and lesson reads. Instructor, vehicle and invoice lists returned 200 for staff and owner and 403 for instructor and learner. Development defaults to mocks. Override explicitly as above.
- Earlier SQLite browser evidence covered staff booking. Current browser access unavailable. Retest logout, refresh, forbidden navigation, loading and error states, trial and conversion, payment, roster, booking, move, cancel, My Day, completion, learner progress and assistant at desktop and phone widths. Check network calls against /v1. No physical mobile sign-off.
- Bandit flagged bearer token type B105 (public constant). B608 cleared after fixed profile queries. Initial pip-audit path invocation failed. A pinned inventory of 43 installed packages passed pip-audit with no known findings. npm audit reported one high and one moderate finding involving react-router and react-router-dom. Review redirects, path matching and SSR advisories with M1. No SSR observed. No forced upgrades.
## Final suite

58 passed, zero failed, zero skipped. One Starlette TestClient httpx deprecation warning. The first teaching-hours regression failed before 55289e7 and passed after UTC normalization. No end-to-end licensing, compensation, fleet replacement, notification or shared database sign-off.
## Superseding M3 migration check • 43c880b

Exported the remote backend separately. Its SQLite suite passed 39 tests with one warning, separate from M2's 58. On a fresh private PostgreSQL 18 database, upgrade head reached 0004_shared_schema, the single head. Alembic check reported no new operations. Observed 24 application tables plus alembic_version, 38 foreign keys, 63 public indexes, invoice_no_seq and all three exclusions. Two seed runs left 12 cars, six scooters and ten users, all instructors.

For this review only, ran the M2 training_postgres harness with its schema creation block replaced in memory by the migrated database engine. No metadata creation. At READ COMMITTED all three races gave one 200 and one 409. Adjacent rows succeeded and direct overlaps triggered the expected named exclusions. This does not test downgrade or existing-schema upgrades. Supabase read-only retry timed out with health 503.
## Merged run e395d6b • 19 December 2026

59 pytest cases passed with one Starlette TestClient warning, zero failures or skips. TypeScript and Vite built 1,720 modules. On another empty local PostgreSQL database the merged migration, Alembic check, two seed passes and migrated-table race checks above passed. The separate one-off FastAPI TestClient rehearsal created a car enquiry, booked a trial, received 409 for premature conversion and supplied the trial start as now to the assigned instructor completion service. Conversion then yielded 20 lessons. A repeated INR 250.25 payment left INR 8,599.75 due. Availability, booking, move, stale move rejection and cancellation returned the expected results. This rehearsal used a test staff token.

A second migrated database hosts the demo. Fixture setup warned about a null lookup for an absent car enrollment and then created the fallback learner and enrollment. Live HTTP checks confirmed four logins, correct CORS, three lessons for the learner, one active enrollment, one instructor lesson today, learner invoice denial and assistant response. Supabase still timed out with 503. Browser checks remain manual. See [Demo](DEMO.md).
## M2 final integration · 19 December 2026

On local main, python -m pytest -q ran 73 tests with zero failures, zero skips and one Starlette TestClient deprecation warning. Added test_owner_auth.py, test_owner_finance.py, test_owner_seed.py, test_owner_fleet.py and test_owner_licensing.py. Coverage includes account scope, grant redemption, denial after disable, expiry, parent revocation, throttling, pricing, duplicate payment defense, course credits, conversion rollback, breakdown and inbox isolation, licensing dates, results, restricted reports and learner dashboard. The reset refusal guard was tested without invoking a reset. A destructive reset rollback was not exercised.

Fresh private PostgreSQL firstgear_test reached 0005, seeded twice with 13 accounts, one linked learner and 18 vehicles, then reached 0006 with no pending Alembic differences. In a test shell configured for that dedicated database on 127.0.0.1 port 55483 only, python -m tests.owner_postgres adds two small fixture payments and checks same-invoice replay and cross-invoice conflict with separate sessions. Both passed. python -m tests.training_postgres also passed three resource races, direct overlaps and adjacency using separate schemas.

One-off PostgreSQL checks exercised CRM trial completion with a simulated start time, actual conversion and payment, moving and cancelling, linking an email, invitation, activation, learner sign-in and dashboard, licence issue, test reservation, owner report denial and owner access. The new C3 helper also passed separate PostgreSQL receipt replay and rollback. No shared writes or browser verification. Last-credit and simultaneous breakdown-versus-booking races still need dedicated integration cases.


## 2026-12-19 workspace regression

81 backend tests passed with one warning using isolated SQLite. The TypeScript and Vite production build passed. Browser checks used temporary database accounts through real FastAPI routes. Staff and owner overviews loaded. Staff updated the account display name, marked a notification read, navigated Schedule → Front office → Add enquiry, opened a learner record, and created and revoked a parent link. A fresh link counted down from 24 hours. Instructor My Day and learner My Training opened with working profile menus. The assistant returned the staff unread count and learner package balance in local mode. One generic Groq classification was tested separately before disabling it. No browser test used shared Supabase accounts. PostgreSQL concurrency tests were not part of this run.

## 2026-12-19 assistant role and visibility fix

Focused assistant and workspace tests passed: 33 passed; the complete backend suite passed: 93 passed, 1 existing Starlette TestClient deprecation warning. The Vite TypeScript and production build passed. Learners now get an upcoming-class prompt and an answer built from their own scheduled lessons. Instructor schedule prompts stay assigned-instructor scoped; school metrics remain office-only. Launcher visibility is limited to relevant office pages and the learner/instructor training workspaces; it is hidden on Road Rush, learner detail, invoice detail, login and parent views. Live Supabase checks after backend restart confirmed login, role-specific suggestions, a learner-only upcoming-class answer, and a school-wide next lesson for staff.
