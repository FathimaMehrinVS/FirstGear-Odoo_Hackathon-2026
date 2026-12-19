# Integration verification • 19 December 2026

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

These instructions reuse the **temporary fixtures on this computer only**. They require the ignored auditdir pointer, local PostgreSQL 18 data directory and private URL file. If missing, stop. A fresh checkout needs M3's completed migration and demo runner. Never fall back to a shared URL. From the root in terminal one, after stopping any previous preview API, run

```powershell
Set-Location backend
$dir=Get-Content .venv/auditdir -ErrorAction Stop
$env:DATABASE_URL=Get-Content "$dir/url" -ErrorAction Stop
if ($env:DATABASE_URL -notmatch '^postgresql://fg:[a-f0-9]+@127\.0\.0\.1:55483/postgres$') { throw 'Wrong database' }
$pg='C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe'
& $pg status -D "$dir/db"
if ($LASTEXITCODE -eq 3) { & $pg start -D "$dir/db" -l "$dir/log" -o "-p 55483 -h 127.0.0.1" }
if ($LASTEXITCODE) { throw 'Check private cluster' }
$env:APP_ENV='test'
$env:JWT_SECRET=[guid]::NewGuid().ToString('N')
$env:CORS_ORIGINS='http://127.0.0.1:5182'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8022 --no-access-log
```

In terminal two from the root run

```powershell
Set-Location frontend
$env:VITE_USE_MOCKS='false'
$env:VITE_API_BASE_URL='http://127.0.0.1:8022/v1'
npm.cmd run dev -- --host 127.0.0.1 --port 5182 --strictPort
```

Open http://127.0.0.1:5182/login and http://127.0.0.1:8022/docs. Sign in again after restarting because the signing key changes. Existing fixtures use fixed calendar dates. To repeat concurrency checks after stopping the API in terminal one, keep the guarded test environment, set $env:FIRSTGEAR_DEMO_PASSWORD=[guid]::NewGuid().ToString('N') and run `.\.venv\Scripts\python.exe -m tests.training_postgres`. Requires btree_gist and permission to create a new schema. Each run leaves a separate schema inside the disposable cluster.

## Evidence and limits

- SQLite covers enquiry with pickup, unenrolled trial, instructor completion, conversion, invoice, partial payment, retry, overpayment, scoped picker, extra reversal, refresher and failed billing rollback. Scheduling checks include three shifts, unavailable resources, overlaps, stale moves, repeat cancellation, 179/180/181-minute boundaries, substitute or manual attention, progress trends and assistant isolation. These are API and service checks with fixtures.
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
