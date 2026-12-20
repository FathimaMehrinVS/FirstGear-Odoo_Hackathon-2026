# FirstGear | Training operations

## Current verification status • 19 December 2026

Assistant role scoping and launcher visibility are implemented at `0d92335`. Regression tests cover all four roles, unauthenticated access, schedule scoping, and read-only assistant behavior. The owner assistant was visually exercised against live local API data; this run did not visually verify every role and route.

The expanded synthetic workflow seed supports role accounts, instructors and shifts, linked learners, trials, regular lessons, assessments, billing records, absence/reassignment, and licensing where reference data permits. Local isolated PostgreSQL application and idempotent rerun were previously verified. Remote Supabase writes are guarded by project identity, a successful reviewed dry run, hash confirmation, and explicit authorization; none were executed. Current sandbox could not run the configured Supabase dry run or fresh backend suite because its Python dependency failed with access denied. See [Testing](TESTING.md) for actual evidence and limits.

FirstGear manages a driving school from enquiry to licence. Member 2 owns the shared FastAPI runtime, authentication, instructors, enrolled lesson scheduling, progress and training help. This branch is ready for team review. The integrated shell runs with private fixtures. Shared deployment still requires database verification.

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

Skip environment creation if already installed. Open http://localhost:8000/health and http://localhost:8000/docs. The health route runs a single query. It does not migrate tables or create users. M3 must provide the schema and the team must supply test accounts before login. For frontend startup, use npm.cmd ci and npm.cmd run dev in frontend. Set VITE_API_BASE_URL to http://localhost:8000/v1 and include the browser origin in CORS_ORIGINS (default http://localhost:5173).

## Integrated scope on 19 December 2026

M1 supplies the React shell, enquiry, enrollment and billing. M2 supplies login, instructor profiles and absences, the schedule, slot selection, moves, cancellation, ratings, progress and the floating assistant. M3 supplies vehicle management, eligibility checks and the first three migrations. The scheduling screen selects an instructor and vehicle for an enrolled lesson. The learner purchases teaching time. The selected vehicle reserves a resource. Automatic selection for regular lessons is optional.

The four seeded packages match the supplied list. Two-Wheeler costs INR 3,500 for ten 30-minute lessons. Car Learner costs INR 7,500 for twenty 45-minute lessons. Car + Licence costs INR 10,500 for the same lessons plus licensing services. Refresher costs INR 700 per hour before tax. The licence service itself is missing. No mandatory 30-day course duration was found. The RTO wait belongs to test eligibility.

See [Testing](TESTING.md) for the integrated local preview, evidence and gaps. Never point the demo at the shared database.
## Merged demo

[Open the testing and demo guide](DEMO.md). M3 43c880b is integrated in e395d6b. The shared schema and seed runner passed on a fresh private database. Shared Supabase remains unverified.
## Final integration backend · local main

Use [M2 handover](INTEGRATION.md#final-integration-handover) for pending dependencies. Migration head 0007_conversion_receipt_handoff is required for stable CRM conversion handoffs. The older 0004 preview process and demo database are separate. No shared upgrade has been run. The frontend remains M3's responsibility.

To try the updated API, use a fresh disposable local database with APP_ENV=test, a private JWT_SECRET and DATABASE_URL. Regular demo seeds default to `First Gear-123`; FIRSTGEAR_DEMO_PASSWORD may override it for isolated testing. The guarded synthetic workflow seed requires FIRSTGEAR_DEMO_PASSWORD explicitly; set it to `First Gear-123` when that is the intended demo credential. Set FIRSTGEAR_SEED_ROLES=1 only for an empty isolated firstgear_demo or firstgear_test database on 127.0.0.1. From backend with the virtual environment active, use python -m alembic upgrade head, python -m alembic check, python -m scripts.seed and python -m uvicorn app.main:app --host 127.0.0.1 --port 8024 --no-access-log. Keep parent links off. Use /docs on that server. Never seed, reset or upgrade the shared instance from these instructions.


## Live workspace and optional Groq assistant

Open http://localhost:5173/login. The frontend uses FastAPI only. The assistant appears on office overview, enquiry, schedule and billing pages, and in learner and instructor training workspaces. It is hidden from sign-in, parent views, learner and invoice detail pages, and Road Rush. Its suggestions and introduction change by role. Learner schedule answers use only that learner's own lessons; instructor answers use assigned lessons; office answers use school-wide data. Session history stays in the open workspace. The local mode supports the suggested topics even when Groq is disabled.

Use the ignored backend/.env file. Leave the key blank until ready.

```dotenv
AI_ENABLED=false
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-20b
```

To enable Groq, fill in the key privately, switch AI_ENABLED to true and restart FastAPI. A process environment variable overrides the file. To use the file instead of an inherited Windows key, start the backend from a PowerShell session with Remove-Item Env:GROQ_API_KEY -ErrorAction SilentlyContinue first. This affects only that shell. Never put the key in a VITE variable. Check the mode shown on individual answers.

Groq classifies the question into an allowed topic. The server checks the role and retrieves only matching facts from the database. When Groq is enabled, it receives that limited context and the sanitized question to phrase a grounded answer. If generation is unavailable, the server returns its database-derived answer directly. Avoid personal details. Database connections and unrelated records stay on the server. Unsupported requests cannot execute SQL or change data.
