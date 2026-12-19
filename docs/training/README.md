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

Pending for M2: instructor and skill seed data, trials without enrollment, real billing and fleet adapters, mobile walkthroughs and concurrent booking tests. The current UI takes an enrollment number and records one skill at a time. The API accepts multiple skills. Signing out or refreshing loses the in-memory session. No Ollama, dues or licence answers are included.
## Temporary local preview

On the M2 development PC, open http://127.0.0.1:5176/login if already running. To restart from a PowerShell terminal with Node on PATH, use the existing isolated installation:

```powershell
Set-Location (Join-Path $env:TEMP 'firstgear-m2-check-0181f0a')
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Keep the terminal open. Stop with Ctrl+C before restarting. The launcher reads the M2 folders again on startup and uses the existing backend virtual environment. It assumes the current checkout location. This local helper and its dependencies live in Windows Temp and are not shipped with Git. If the folder is cleared the helper must be recreated. The preview does not supply M1's production package.json.
