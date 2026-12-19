# FirstGear | Training operations

FirstGear manages a driving school from enquiry to licence. Member 2 owns the shared FastAPI runtime, authentication, instructors, enrolled lesson scheduling, progress and training help. This branch is ready for team review. It still needs the shared schema and application shell for a live demo.

[Implementation journal](DEV_LOG.md) · [API examples](API_REFERENCE.md) · [Verification](TESTING.md) · [M1 and M3 handoff](INTEGRATION.md)

## How a request moves through FirstGear

```mermaid
flowchart LR
    UI[React and TanStack Query] -->|Bearer token| API[FastAPI router]
    API --> Guard[Load user and check role]
    Guard --> Service[Training rules]
    Service --> Session[SQLAlchemy session]
    Session -->|Psycopg| PG[(Supabase PostgreSQL)]
    Service -. paid lesson .-> Billing[M1 billing]
    Billing --> Session
```

The router validates the request with Pydantic. A role guard checks the current account, then a service checks business rules. The route commits the session after the service succeeds. A flush sends changes to the database without committing them. This gives billing a lesson ID while allowing both writes to roll back if charging fails.

## Where to look

| Path | Responsibility |
| --- | --- |
| backend/app/main.py and core/ | App factory, settings, sessions, authentication dependencies, request IDs and errors |
| backend/app/modules/auth/ | User model, bcrypt password checks and signed JWTs |
| backend/app/modules/instructors/ | Profiles, absence model and shift windows |
| backend/app/modules/scheduling/ | Lesson and skill models, availability, bookings, absences, outcomes and reporting helpers |
| backend/app/modules/assistant/ | Rule-based answers, scoped to the signed-in user |
| backend/tests/test_{runtime,auth,instructors,scheduling}.py | Pytest checks including assistant isolation |
| frontend/src/shared/auth/ | Session provider, login and role guards |
| frontend/src/modules/training/ | React TypeScript screens, routes, navigation, learner tabs and help widget |

## Start the API locally

Use Python 3.12 and PowerShell from the repository root. Configure DATABASE_URL in the ignored root .env and a private JWT_SECRET of at least 32 characters in backend/.env. Use the database connection supplied by the team. Backend settings override the root file. Process variables override both. Keep secrets out of frontend variables.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --no-access-log
```

Skip environment creation if already installed. Open http://localhost:8000/health and http://localhost:8000/docs. The health route runs a single query. It does not migrate tables or create users. M3 must provide the schema and the team must supply test accounts before login. For frontend startup, follow M1's package scripts once available. Set VITE_API_BASE_URL to http://localhost:8000/v1 and include the browser origin in CORS_ORIGINS (default http://localhost:5173).

## Current scope

Implemented in code: role-based access, instructor registration and roster, availability for enrolled learners, booking and changes, lesson balances, absences, substitute selection, outcomes, progress and rule-based help. React components passed isolated type checks.

M1 now supplies CRM, enrollment, invoicing, the frontend shell and shared API client. The instructor can complete an M1 trial before enrollment. Login persists through refresh via local storage. M3 fleet, licensing, migrations, seed coordination and concurrent PostgreSQL checks remain pending.
## Run the integrated frontend

From frontend use npm.cmd ci on a fresh checkout and npm.cmd run build for the TypeScript and Vite build. For API mode in a PowerShell terminal with an initialized backend:

```powershell
$env:VITE_USE_MOCKS = 'false'
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000/v1'
npm.cmd run dev
```

Open http://localhost:5173/login. The checked-in development configuration enables front-office mocks by default. The previous standalone M2 preview predates M1's imports and database models. Use the merged application for integration.
## Combined local demo

The schedule now lists active learners and courses. A learner with one active course gets it automatically. On this development PC a temporary helper runs the merged application against a disposable local database. The helper lives outside Git and requires the installed dependencies. When the demo is stopped, launch it from PowerShell:

```powershell
Set-Location (Join-Path $env:TEMP 'firstgear-m2-check-0181f0a')
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\combined.ps1
```

Open http://127.0.0.1:5177/login. This uses the combined API on port 8017. The vehicle rows and sequence are simulated. Use only demo accounts.
## Instructor management
Open Instructors and absences on Schedule. Staff and owners see names, shifts and qualifications. Confirming a leave interval in India time shows the number reassigned and IDs needing attention. Owners can register profiles for existing active instructor accounts.
## Training seed data
The demo seed creates ten qualified instructors and five skills each for cars and scooters. Stable account emails and skill codes prevent duplicates. Existing profiles and passwords remain untouched. SQLite uses an integer user key for automatic IDs while PostgreSQL keeps BIGINT.
