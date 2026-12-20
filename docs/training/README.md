# FirstGear training and operations

This guide covers the shared FastAPI foundation and the training workflows used by Staff, Instructors, Learners and Owners. For the whole product, roles and contribution overview, see the [project README](../../README.md).

## Current scope

- **Staff:** enquiries, learner records, scheduling, billing and operational licensing.
- **Owner:** business reporting, courses and prices, account invitations, instructor oversight and fleet administration.
- **Instructor:** assigned lessons, outcomes and ratings, own availability and absences.
- **Learner:** own lessons, time-first booking, cancellation/rescheduling, lesson credits, invoices/payments, progress, licensing status and Road Rush practice.
- **Assistant:** role-aware, read-only answers grounded in facts retrieved from authorized database queries. When configured, Groq phrases answers from the limited context; it cannot execute arbitrary SQL or change records.

## Architecture

```mermaid
flowchart LR
  UI[React and TanStack Query] -->|JSON with bearer token| API[FastAPI /v1]
  API --> Auth[JWT identity and role checks]
  Auth --> Service[Domain services]
  Service --> ORM[SQLAlchemy]
  ORM --> DB[(PostgreSQL / Supabase)]
  Service -. permitted facts only .-> Groq[Optional Groq response phrasing]
```

The API validates request data with Pydantic, checks the signed-in role, then applies business rules in a domain service. SQLAlchemy persists the result. Transactions keep related operations such as booking plus billing atomic. PostgreSQL exclusion constraints are the final protection against simultaneous overlapping resource reservations.

## Main folders

| Location | Responsibility |
| --- | --- |
| `backend/app/core/` | Settings, database sessions, authentication dependencies, errors and logging |
| `backend/app/modules/` | Auth, CRM, enrollment, learners, scheduling, billing, fleet, licensing, reports, notifications, assistant and Road Rush APIs |
| `backend/alembic/versions/` | Versioned PostgreSQL schema migrations |
| `backend/tests/` | API, service, security, migration and workflow tests |
| `frontend/src/shared/` | API client, session state, route guards, layouts and shared components |
| `frontend/src/modules/training/` | Learner and instructor training views and assistant widget |
| `frontend/src/modules/front-office/` | Staff and Owner screens, licensing and Road Rush |

## Local setup

Use Python 3.12, Node.js and npm. Configure a private root `.env` and/or `backend/.env` with `DATABASE_URL` for the intended PostgreSQL/Supabase database and a private `JWT_SECRET` of at least 32 characters. Process environment variables override files. Never put database or Groq secrets in `VITE_` variables. Confirm the database identity before applying migrations or running a seed.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In another terminal:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open `http://localhost:5173`. The API defaults to `http://127.0.0.1:8000`; health is `/health` and Swagger is `/docs` outside production mode. Database migrations and seeding are separate operations. Do not run them against a shared database unless the target and operation have been reviewed and approved.

## Developer references

[API reference](API_REFERENCE.md) · [Testing and evidence](TESTING.md) · [Integration contracts](INTEGRATION.md) · [Demo walkthrough](DEMO.md) · [Development journal](DEV_LOG.md)
