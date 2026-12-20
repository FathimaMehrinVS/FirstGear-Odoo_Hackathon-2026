# FirstGear Driving School Management System

FirstGear DSMS is a web application for managing a driving school's learner journey, staff operations, teaching schedule, fleet, billing, licensing and learner practice. It combines an operations workspace with a learner workspace and a browser based 3D driving game.

> **Project status:** This repository contains an integrated prototype. Frontend compilation and selected backend checks have been run, but live Supabase connectivity, complete browser workflows and production deployment need verification in the target environment. Road Rush feedback is for practice and is not a driving licence assessment.

## Contents

- [Product flows](#product-flows)
- [Architecture](#architecture)
- [Technology](#technology)
- [Repository map](#repository-map)
- [Run locally on Linux](#run-locally-on-linux)
- [Database and demo data](#database-and-demo-data)
- [Road Rush game](#road-rush-game)
- [API and security](#api-and-security)
- [Verification](#verification)
- [Further documentation](#further-documentation)

## Product flows

### Staff and owner: enquiry to learner

1. Staff or an owner opens **Overview** to see front office activity and quick actions.
2. They record an enquiry with the learner's contact and course interest.
3. They can schedule a trial lesson. A completed trial advances the enquiry for conversion.
4. They convert an eligible enquiry into a learner and active course enrollment. Conversion can create the corresponding invoice and licensing application where the selected course includes licensing.
5. They review the learner record, lesson history, balances and billing details.

Frontend routes include `/overview`, `/enquiries`, `/learners`, `/learners/:id`, `/billing` and `/billing/invoices/:id`.

### Learner: account to training

1. The learner signs in. The browser stores a bearer access token and requests their profile.
2. **My training** loads the learner's lessons, active course enrollments, lesson balance and instructor feedback.
3. The learner selects a date and course enrollment, checks open lesson times, then selects an instructor and vehicle when the chosen slot offers them.
4. The learner can review upcoming or past lessons and move or cancel eligible bookings.
5. Completed lesson feedback appears under progress. The instructor records ratings and remarks after a lesson.
6. **Road Rush** offers City Run and Parking Practice (details below).

Learner pages: `/m/home` for training and `/m/road-rush` for practice. The routes require the learner role unless running local preview mode.

### Instructor: daily lessons to feedback

1. An instructor signs in and opens `/m/today`.
2. The page loads the instructor's assigned lessons for the day.
3. After a lesson, the instructor records skill ratings and notes, or records a no-show. The backend validates the lesson state and updates learner progress.
4. An instructor can manage availability and report an absence; scheduling checks availability before a booking or move.

### Billing and fleet operations

1. Staff and owners review invoices and outstanding dues in **Billing**.
2. A payment is recorded against an invoice; billing rules calculate tax and update its balance.
3. Staff and owners manage vehicle records and availability through fleet endpoints and the workspace.
4. Owners can review operational and financial summaries through reports.

### Parent view

Staff or owners can issue a time-limited parent share link. A parent sees a restricted learner summary using the link token. Parent sharing is disabled by default and must be deliberately enabled in backend settings. Treat the link as a private bearer credential.

### End-to-end request flow

```mermaid
flowchart LR
    Browser[React workspace] -->|HTTP JSON and bearer token| Router[FastAPI router]
    Router --> Auth[Authenticate account and role]
    Auth --> Service[Module service and business rules]
    Service --> ORM[SQLAlchemy session]
    ORM --> DB[(PostgreSQL / Supabase)]
    Service --> Response[Pydantic response]
    Response --> Browser
    Game[Three.js game] -->|checkpoint and attempt data| Router
    Coach[Optional Groq coach] -. optional text .-> Service
```

The frontend calls FastAPI. The router validates input, authentication and role; a module service applies business rules and reads or writes PostgreSQL through SQLAlchemy. Alembic manages schema changes. The frontend does not connect directly to Supabase.

## Architecture

The backend is a **modular monolith**. `backend/app/main.py` discovers each module's router and mounts it below `/v1`. Modules own route handlers, Pydantic schemas, SQLAlchemy models and domain services. Shared code under `backend/app/core` provides configuration, database sessions, authentication, errors, request logging and login limits.

The frontend is a **React single page application**. `frontend/src/App.tsx` defines public, staff, instructor and learner routes. React Query manages asynchronous server data and cache invalidation. Axios adds the bearer token and uses `/v1` by default. During Vite development, requests to `/v1` proxy to `http://127.0.0.1:8000`.

The database is PostgreSQL. The repository accepts a PostgreSQL connection string, including a Supabase PostgreSQL connection string. Supabase hosts the database; the app's authentication is its own user table and JWT flow, not Supabase Auth.

## Technology

| Area | Technologies |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, React Router, TanStack Query, Axios, Lucide, Three.js |
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, Alembic, Psycopg, PyJWT, bcrypt |
| Data | PostgreSQL; Supabase can host PostgreSQL |
| Optional language model | Groq API, called from the backend only |
| Interface | Dark FirstGear theme with orange accents; responsive learner and staff workspaces |

## Repository map

```text
backend/
  app/
    core/                 Settings, DB sessions, security, errors, middleware
    modules/              auth, CRM, learners, enrollment, scheduling, billing,
                          fleet, instructors, licensing, notifications, reports,
                          assistant and game
  alembic/versions/       Schema migrations
  scripts/                Demo and test-data seed scripts
  tests/                  Backend tests
frontend/
  src/
    App.tsx               Route and role entry points
    shared/               API client, authentication, layouts and shared UI
    modules/front-office/ Staff dashboards and Road Rush screens
    modules/landing/      Public FirstGear landing page
    modules/training/     Learner and instructor training workspace
docs/                     Integration, workflow, testing and game notes
```

## Run locally on Linux

### Requirements

- Python 3.12 and `venv`
- Node.js and npm
- PostgreSQL connection details for a disposable development database

### Configure environment

Copy the example and generate a private signing key:

```bash
cp .env.example .env
python -c 'import secrets; print(secrets.token_hex(32))'
```

Set `DATABASE_URL` to the intended PostgreSQL database and `JWT_SECRET` to the generated value. Keep `.env` out of Git. Do not use the example database URL for Supabase; use the connection string supplied by your project administrator.

Settings load the repository root `.env`, then `backend/.env`; process environment variables have the highest priority. Later files can override earlier values. If the backend connects to `localhost` unexpectedly, check for an exported `DATABASE_URL` and a conflicting entry in `backend/.env`. To show the host the current configuration resolves to, run from `backend` with the virtual environment active:

```bash
python -c 'from app.core.config import settings; from urllib.parse import urlsplit; print(urlsplit(settings.database_url).hostname)'
```

`AI_ENABLED` defaults to false. To enable the optional Groq features, set `AI_ENABLED=true`, set `GROQ_API_KEY` in a backend-only environment file, and restart FastAPI. Never use a `VITE_` variable for this key. Do not leave empty values in `backend/.env` for settings that should come from root `.env`.

### Install and prepare the backend

From the repository root:

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Use an isolated, disposable PostgreSQL database. Review its target and current schema before applying migrations. Then, from `backend`:

```bash
python -m alembic upgrade head
```

The current migration head is `0011_merge_enquiry_and_parking`. It joins the nullable enquiry email migration and saved parking attempts migration; both feature migrations run before the merge revision. This command changes the configured database schema; check the target `DATABASE_URL` before running it.

### Seed an isolated local demo database

`python -m scripts.seed` populates course, training and fleet demo data. Run seed scripts only against an isolated disposable local database; do not point them at shared or production Supabase data.

Role seeding requires `APP_ENV=local` or `test`, a database hosted on `127.0.0.1` named `firstgear_demo` or `firstgear_test`, `FIRSTGEAR_SEED_ROLES=1`, and `FIRSTGEAR_DEMO_PASSWORD` set privately (12 to 72 UTF-8 bytes). These guards apply to role seeding; keep all seed activity isolated.

Example after verifying the configured database is the intended disposable local database:

```bash
export APP_ENV=local
export FIRSTGEAR_SEED_ROLES=1
read -rsp 'Demo password: ' FIRSTGEAR_DEMO_PASSWORD; echo
export FIRSTGEAR_DEMO_PASSWORD
python -m scripts.seed
unset FIRSTGEAR_DEMO_PASSWORD
```

The script creates owner, staff and learner demo accounts if enabled and absent. It does not print a default password. See [test data inventory](docs/testing/TEST_DATA_INVENTORY.md) for additional seed details.

### Start backend and frontend

Terminal 1, from `backend` with `.venv` active:

```bash
python -m uvicorn app.main:app --reload
```

API health check: `http://127.0.0.1:8000/health`. In local mode, interactive API docs are at `http://127.0.0.1:8000/docs`. Health checks database connectivity; it does not migrate schema or create accounts.

Terminal 2, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. The frontend calls `/v1` and Vite proxies it to the local backend. `VITE_API_BASE_URL` can be set when using a different API origin; configure the matching backend `CORS_ORIGINS` too.

To inspect learner and Road Rush screens without signing in, start Vite in development and open `/m/home?preview=1` or `/m/road-rush?preview=1`. Preview uses sample data and does not save to the database. This switch is development-only.

## Database and demo data

Alembic migrations define the relational schema. Files are in `backend/alembic/versions/`; `0009_merge_heads.py` joins the earlier game, conversion and instructor availability branches before the parking migration.

Important relationships include:

- A `User` has a role and may link to a learner or instructor profile.
- Enquiries can create trial lessons and convert into learner enrollments.
- Lessons reference an enrollment, learner, instructor and vehicle where assigned.
- Enrollments track course credits; booking and billing services validate the balance.
- Lesson completion records progress ratings and remarks.
- Road Rush sessions and checkpoint events store City Run results; parking attempts store parking telemetry and scoring.

Seed scripts are not migrations. `backend/scripts/reset_demo.py` is destructive; never run it against shared data.

## Road Rush game

Road Rush is a Three.js browser game for learner practice. It currently has two stages.

### City Run

- The learner reads a briefing, chooses a car or two-wheeler, and starts a 3D city route.
- The speed checkpoint accepts at or below 30 km/h.
- The STOP checkpoint accepts 1.5 km/h or below at the line; feedback describes a complete stop.
- The backend stores session and checkpoint results and awards points from submitted checkpoint speeds.
- After a finished run, `/v1/game/sessions/{session_id}/review` returns recorded checks and advice. When AI is enabled, Groq writes a constrained summary based on those checks. Deterministic advice is the fallback.

### Parking Practice

- The learner chooses **Parking practice**, reads instructions, then drives or reverses into a marked bay.
- Keyboard: W/Up forward, S/Down reverse, A/D/Left/Right steering, Space brake. Touch controls are included.
- The whole car must fit in the bay, align within 12 degrees, and stay at or below 0.5 km/h for two seconds.
- Each distinct cone or boundary contact deducts 10 practice points from 100.
- Completed attempts can be saved with `POST /v1/game/parking-attempts` after migration `0010_parking_attempts` is applied.

### AI boundaries and prototype limits

Groq is optional and runs on the backend for the pre-drive briefing, the City Run review summary and the role-scoped assistant. AI text does not determine checkpoints or scores, and Road Rush does not use RAG. When Groq is disabled or unavailable, fixed rules and advice are used.

Parking movement, contacts, speed and hold duration come from the browser. The backend validates ranges and recalculates bay position and score from that telemetry, but does not independently replay the 3D movement. This is suitable for practice, not tamper-resistant scoring. Game results do not issue licences or replace instructor assessment.

See [Road Rush parking details and review checklist](docs/ROAD_RUSH_PARKING.md).

## API and security

All application endpoints are mounted at `/v1`. In non-production mode, FastAPI serves interactive docs at `/docs` and OpenAPI JSON at `/openapi.json`; production configuration disables these routes.

| Feature | Example routes |
| --- | --- |
| Authentication | `POST /v1/auth/login`, `GET /v1/auth/me` |
| Front office | `/v1/front-office/summary`, `/v1/enquiries`, `/v1/courses` |
| Learners and enrollment | `/v1/learners`, `/v1/enrollments`, `/v1/scheduling/enrollments` |
| Scheduling and progress | `/v1/availability`, `/v1/lessons`, `/v1/learners/{id}/progress` |
| Billing | `/v1/invoices`, `/v1/dues`, `/v1/invoices/{id}/payments` |
| Fleet and instructor | `/v1/vehicles`, `/v1/instructors`, `/v1/instructors/me/availability` |
| Licensing and reports | `/v1/licences`, `/v1/reports/summary`, `/v1/reports/operations` |
| Road Rush | `/v1/game/briefing`, `/v1/game/sessions`, `/v1/game/parking-attempts` |

Protected endpoints use signed bearer tokens. Role checks are enforced in the backend, and learner and instructor services scope data to the signed-in identity. Passwords use bcrypt hashes. Login requests are rate limited. Parent links are bearer tokens and should be handled privately. Error responses use a shared JSON format.

## Verification

Frontend production build:

```bash
cd frontend
npm run build
```

Backend tests (configure an appropriate isolated test environment first):

```bash
cd backend
source .venv/bin/activate
python -m pytest
```

Database-backed tests may need PostgreSQL and isolated test configuration. Never run tests, migrations, seeds or resets against production or shared data. See [test results](docs/testing/TEST_RESULTS.md), [workflow test guide](docs/testing/WORKFLOW_TEST_GUIDE.md) and [integration testing](docs/final-integration/INTEGRATION_AND_TESTING.md) for coverage and known limits.

## Further documentation

- [Project file guide](docs/file-purpose.md)
- [Front office and revenue](docs/front-office.md)
- [Training API reference](docs/training/API_REFERENCE.md)
- [Training setup notes](docs/training/README.md)
- [Supabase connection notes](docs/testing/SUPABASE_CONNECTION.md)
- [Road Rush parking guide](docs/ROAD_RUSH_PARKING.md)
- [Team ownership](docs/team-ownership.md)
