# Verification record | 19 December 2026

| Check | Observed result | What it establishes |
| --- | --- | --- |
| Full backend pytest run | 21 passed, 1 warning, 20.90 seconds | Application rules tested with isolated fixtures. Starlette TestClient warns about the HTTP client dependency |
| PostgreSQL dialect | Three GiST exclusions compiled | Generated definition only. No concurrent PostgreSQL writes tested |
| Supabase | Psycopg selected, SELECT 1 returned 1, GET /health returned 200 | The configured connection worked. No database writes or migrations |
| Schema visibility | No matches for ten expected public tables | These tables were absent or inaccessible to this connection |
| Frontend | Strict TypeScript exited 0 before and after mobile fix | Isolated check of all M2 TS and TSX files. No shared app build or browser test |
| Booking key check | 1,000 distinct 32-character hexadecimal keys without randomUUID | The helper ran using getRandomValues in Node. This is not a phone test |

The visibility query checked users, instructors, instructor_absences, lessons, skills, lesson_skill_ratings, learners, enrollments, courses and vehicles. A successful health check does not guarantee these tables are migrated.

## Repeat automated checks

Use the installed environment from [setup](README.md). In a fresh PowerShell window from backend, override settings for this test process so a real database is not required.

```powershell
$env:DATABASE_URL = 'postgresql://localhost/unused'
$env:JWT_SECRET = [guid]::NewGuid().ToString('N')
.\.venv\Scripts\python.exe -m pytest -q --tb=short
```

Close that window before the live check. test_runtime.py covers the health response, request ID and missing route. test_auth.py exercises four roles, invalid passwords, protected access and deactivation. test_instructors.py checks roster privacy, registration and shift edges. test_scheduling.py covers conflicts, adjacent lessons, duplicate requests, extra charges via a mock, cancellation boundaries, stale updates, privacy, skill trends, instructor replacements and chat isolation.

The in-memory SQLite fixtures supply simplified external tables. They do not reproduce PostgreSQL row locks or exclusion enforcement. The tests do not prove that invoices are updated or that all HTTP routes work together.

For frontend checks the isolated project used React 19, React DOM 19, matching type packages, React Router DOM 7, TanStack React Query 5, Vite 6 and TypeScript 5. Copy frontend/src into an isolated workspace with those dependencies and this tsconfig.json, then run `pnpm exec tsc`.

```json
{
  "compilerOptions": {
    "target":"ES2022", "module":"ESNext", "moduleResolution":"Bundler",
    "jsx":"react-jsx", "types":["vite/client"], "strict":true,
    "skipLibCheck":true, "noEmit":true
  },
  "include":["src/shared/auth","src/modules/training"]
}
```

## Manual acceptance after integration

1. In a fresh terminal start the API and request /health. Verify 200. Use /docs with seeded test accounts and confirm /v1/auth/me returns the expected linked IDs. Check a learner receives 403 on the staff roster.
2. Use a dedicated test database after M3 migration. Inspect the constraints using [the read-only query](INTEGRATION.md). Book a lesson, replay its key, and confirm the ID and charge count stay unchanged.
3. From separate sessions submit simultaneous overlapping bookings sharing only a car, then only an instructor, then only a learner. Use distinct keys. Expect one success and one matching 409 per pair. Verify adjacent lessons succeed.
4. Test cancellation 179, 180 and 181 minutes before start. Only the first uses credit. Rebook the released slot. Test moving with an old version. Verify an extra booking and early cancellation update the actual M1 invoice in the same transaction.
5. Register an absence with a substitute and another without. Verify reassignment or a visible attention flag. Complete a started lesson as its instructor and confirm progress and privacy using two learners.
6. Once M1 mounts the routes, verify all four roles in a browser and on a phone. Check the booking form, confirmation prompts, logout, feedback and next lesson. Test M3 fleet unavailability and reports.

Steps requiring shared tables, real billing, fleet services, simultaneous PostgreSQL clients or the shared UI are pending. Never use shared production records for these scenarios.
## Visual preview walkthrough

Use the role buttons, or enter the disposable example shown on the login page. Never enter real credentials. Demo changes are local to the preview session.

1. Select Staff, choose tomorrow and enter enrollment 1. Pick a time, instructor and vehicle. Booking uses an inline form. Use Move or Cancel on a future lesson. Move is disabled inside three hours.
2. As Owner open Instructor tools to register the additional fixture profile or mark an instructor absent tomorrow. This panel is temporary and uses the existing API. Staff can view and record absences.
3. As Instructor use My day to score a started lesson and leave feedback. Before 06:00 India time today's lessons have not started.
4. As Learner inspect progress, history and next lesson. Expand Training help and ask about lessons left. Restart the local demo API to reset data.

Browser checks on 2026-12-19 confirmed login rendering, role shortcuts, availability and countdown, roster, instructor rating controls, learner scores and an assistant response. The isolated Vite build and strict TypeScript passed. Write actions were not all exercised in the browser.
## Merged application verification

After merging M1, 22 tests passed with one warning and npm.cmd run build passed. test_training_integration.py uses the real CRM, enrollment and billing services, an isolated vehicle fixture and a local nextval substitute. It covers trial booking, unauthorized instructor rejection, completion, conversion, a course lesson, an extra lesson, retry and invoice reversal. The previous preview walkthrough describes the pre-merge standalone shell only.
## Integrated browser check

23 tests passed, one warning. The merged React 18 frontend passed TypeScript and Vite build. In API mode with local SQLite fixtures, staff sign-in opened the M1 overview. Schedule displayed a named enrollment. Booking a free slot changed the remaining count from 14 to 13, increased booked sessions from 4 to 5 and displayed the new lesson. This check did not use shared Supabase or verify concurrent writes.
2026-12-19 • 23 tests passed with one warning, including owner visibility, disappearance after registration and staff denial. TypeScript and Vite production build passed.
2026-12-19 • 24 tests passed with one warning. SQLite checked missing password rejection, bcrypt verification, repeat execution, preservation of edited names and caller rollback. No shared database writes. Instructor panel commit d011549.
