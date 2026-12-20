# FirstGear Driving School Management System

**Live application:** [first-gear-odoo-hackathon-2026.vercel.app](https://first-gear-odoo-hackathon-2026.vercel.app)

FirstGear is a role-based web application for managing driving-school operations and learner training. It brings enquiries, enrolments, lesson scheduling, instructor feedback, billing, vehicle operations, licensing and learner practice into one application.

The web client is deployed on Vercel. Its API is a FastAPI service backed by PostgreSQL; PostgreSQL can be hosted by Supabase. The browser communicates with the API and does not connect directly to the database.

## Product areas

### Public access and accounts

- The public landing page introduces the service and links to sign-in.
- Sign-in returns a signed bearer token. The client uses it for authenticated API requests.
- Backend role checks protect staff, owner, instructor and learner routes.

### Staff front office

- **Operations overview:** enquiry, lesson and payment summaries with common actions.
- **Enquiries:** create and manage prospective learner records, schedule trial lessons and convert eligible enquiries.
- **Learners:** find learner records and view learner details, history and linked training information.
- **Schedule and instructors:** manage lessons, availability, instructor assignment and lesson outcomes.
- **Billing:** review invoices and dues, inspect invoice details and record payments.
- **Licensing:** manage licensing applications and attempts.

### Owner workspace

Owners have access to business summaries, course and pricing administration, staff access, instructors, fleet, finance and reports.

### Instructor workspace

Instructors open **My Day** to see assigned lessons. They can record lesson completion with skill ratings and feedback, record no-shows, manage availability and report absences. Scheduling checks instructor and vehicle availability when booking or moving lessons.

### Learner workspace

Learners open **My Training** to review lessons, course enrollments, lesson balance and instructor feedback. They can choose an enrollment and date, check available slots, book lessons and move or cancel eligible bookings. Completed lesson feedback and skill ratings appear in the progress view. Learners can also review the current licensing stage, learner licence expiry and driving test attempts recorded by the school.

Learners can also open **Road Rush**, which includes a city driving exercise and a parking exercise.

## Main workflows

### Enquiry to learner

1. Staff records an enquiry and the learner's course interest.
2. Staff schedules and records a trial lesson.
3. An eligible enquiry is converted into a learner and course enrollment.
4. The conversion flow creates associated invoice and licensing records when required by the selected course.
5. Staff can review the learner record, training, billing and licensing information.

### Lesson scheduling and progress

1. The learner chooses an enrollment and date.
2. The API returns available lesson slots based on course, learner balance, instructor availability and vehicle availability.
3. The learner books a slot and can manage eligible upcoming bookings.
4. The instructor records the lesson outcome, skills and written feedback.
5. The learner's lesson history and progress reflect the recorded outcome.

### Billing

1. Staff reviews an invoice and current balance.
2. A payment is recorded against the invoice.
3. Backend billing rules update the invoice balance and payment history.

### Road Rush

1. The learner reads the city-run rules and chooses a car or two-wheeler.
2. The learner drives the 3D route and responds to the speed and STOP checkpoints.
3. Checkpoint results are recorded by the API; the finished session provides a score and review.
4. The learner can alternatively open Parking Practice, read its instructions and steer or reverse into a marked bay.
5. A completed parking attempt can be saved to the learner's account.

## Technical architecture

```mermaid
flowchart LR
    Browser[React and Three.js client] -->|HTTPS JSON and bearer token| API[FastAPI application]
    API --> Auth[Authentication and role checks]
    Auth --> Domain[Domain modules and business rules]
    Domain --> ORM[SQLAlchemy]
    ORM --> DB[(PostgreSQL hosted by Supabase)]
    Domain -. optional AI text .-> Groq[Groq API]
```

The backend is a modular monolith. `backend/app/main.py` discovers module routers and mounts them under `/v1`. Each domain module contains route handlers and service logic, with schemas and SQLAlchemy models for its API and data. Shared backend code handles configuration, database sessions, authentication, validation errors, login limits and request logging.

The frontend is a React single-page application. React Router defines public and role-protected routes. TanStack Query manages server data and cache updates. Axios sends requests to `/v1` by default and attaches the stored bearer token. Three.js renders Road Rush scenes in the browser.

Alembic migrations define and version the PostgreSQL schema. The application uses its own user records and JWT authentication; it does not use Supabase Auth.

## Technology

| Layer | Technology |
| --- | --- |
| Web client | React 18, TypeScript, Vite, React Router, TanStack Query, Axios |
| 3D practice | Three.js |
| Backend API | Python 3.12, FastAPI, Pydantic, SQLAlchemy 2 |
| Database | PostgreSQL; Supabase can host the database |
| Schema changes | Alembic |
| Authentication | bcrypt password hashes and signed JWT bearer tokens |
| Optional AI | Groq API called from the backend |

## Routes and API areas

| Workspace | Frontend routes | API responsibilities |
| --- | --- | --- |
| Public | `/`, `/login`, `/activate` | Authentication and account activation |
| Staff | `/overview`, `/enquiries`, `/learners`, `/learners/:id`, `/schedule`, `/billing`, `/billing/invoices/:id`, `/licensing` | Front-office summary, enquiries, learner records, scheduling, billing and licensing |
| Owner | `/owner/*` | Business dashboard, courses, staff, instructors, fleet, finance and reports |
| Instructor | `/m/today` | Assigned lessons, lesson outcomes, skills, availability and absences |
| Learner | `/m/home`, `/m/road-rush` | Enrollments, lessons, availability, progress and Road Rush |
| Parent | `/p/:token` | Restricted learner summary through an issued, time-limited link |

All application endpoints are prefixed with `/v1`. The interactive OpenAPI interface is available at `/docs` when the backend is not configured for production.

## Data and persistence

The backend connects to PostgreSQL through `DATABASE_URL`; the same setting accepts a Supabase PostgreSQL connection string. Supabase is the database host in the configured deployment. All application reads and writes pass through FastAPI services and SQLAlchemy.

Core relationships include:

- A user account has a role and may link to a learner or instructor profile.
- Enquiries can lead to trial lessons and course enrollments.
- Lessons reference the learner enrollment and can be assigned an instructor and vehicle.
- Enrollments track course credits used by scheduling and billing rules.
- Lesson outcomes store completion state, skill ratings and instructor feedback.
- Road Rush city sessions store checkpoint events; parking attempts store parking telemetry and scoring.
- Invoices and payments track charges and remaining balances.

## Road Rush implementation

### City Run

- Fixed practice checks are a speed checkpoint at **30 km/h or below** and a STOP checkpoint at **1.5 km/h or below**.
- The learner uses the displayed keyboard or touch controls to drive the route.
- Session creation, checkpoint events, score finalization and review use authenticated API endpoints.
- The backend calculates checkpoint scoring from submitted checkpoint speeds and stores the recorded outcomes.

### Parking Practice

- Controls: **W / Up** forward, **S / Down** reverse, **A / D** or arrow keys to steer, and **Space** to brake. Touch controls are also available.
- The car must fit inside the marked bay, be within 12 degrees of straight, and remain at or below 0.5 km/h for two seconds.
- Each distinct cone or boundary contact deducts 10 points from a 100-point practice score.
- The browser simulates movement and sends completed telemetry to the backend. The backend validates the submitted values and calculates the stored score, but does not replay the 3D movement. Parking results are practice feedback and are not tamper-resistant assessments.

### Groq integration

When enabled and configured, Groq can produce the pre-drive briefing, the City Run review summary and responses for the role-scoped assistant. The assistant classifies a question into an allowed topic, retrieves a small set of matching facts through role-scoped backend queries, then gives Groq the sanitized question and only that retrieved context to phrase an answer. It cannot run SQL, access unrelated records or change data. A database-derived fallback is used when Groq is disabled or unavailable. Road Rush briefing and review prompts are separately constrained to application rules and recorded game checks. AI does not set driving thresholds, checkpoint outcomes or learner eligibility.

## Team and contributions

The project was built by three members. This summary follows the authored commit history and groups related work by product area; commits include shared integration and fixes across module boundaries.

| Team member | Main contributions |
| --- | --- |
| **Member 1 — Athira V** | Built the React and TypeScript UI foundation, shared components, premium FirstGear styling, public landing and login experiences. Implemented front-office enquiry and learner pages, trial and conversion UI, billing and payment screens, parent views, and learner dashboard improvements. Built Road Rush City Run and Parking Practice, including 3D controls, checkpoints, scoring, saved attempts, results and coaching. Contributed licensing screens and UI refinements. |
| **Member 2 — Asiya Muhammed Sali Thachavallath** | Established the FastAPI and SQLAlchemy runtime, JWT authentication and role guards. Implemented instructor management, shifts and absences, lesson availability, booking and conflict validation, cancellations, rescheduling, outcomes, skill ratings and learner progress. Integrated training with CRM conversion, enrollment, billing, fleet and learner activation. Connected role-aware frontend flows and assistant UI to real APIs. Implemented a read-only, role-scoped RAG-style assistant that retrieves permitted database facts and uses Groq to answer from that context; it cannot run arbitrary SQL or modify records. Added workflow/security tests, seed protections and integration documentation. |
| **Member 3 — Fathima Mehrin V S** | Built shared database infrastructure, Alembic migrations and model registration, PostgreSQL support and GiST scheduling constraints. Implemented fleet and vehicle management, vehicle availability/allocation, licensing and renewal details, fleet events, fines and recovery. Added instructor-availability persistence and shared models such as notifications, audit events and learner licensing. Developed migration, scheduling-conflict, availability, recovery, concurrency and integration tests; added shared fixtures and idempotent demo fleet setup. Documented database setup, integration contracts and deployment. |

These areas summarize the authored commit history and are not exclusive boundaries: the team coordinated shared contracts and cross-module fixes. To inspect individual changes, run `git log --all --author="<name or email>"`.

## Repository structure

```text
backend/
  app/
    core/                 Configuration, database, security, errors and logging
    modules/              Authentication, CRM, learners, enrollment, scheduling,
                          billing, fleet, instructors, licensing, notifications,
                          reports, assistant and Road Rush
  alembic/versions/       PostgreSQL schema migrations
  scripts/                Database maintenance and initialization scripts
  tests/                  Backend test suite
frontend/
  src/
    App.tsx               Public and role-protected application routes
    modules/landing/      Public landing page
    modules/front-office/ Staff and owner screens, Road Rush UI and 3D scenes
    modules/training/     Learner and instructor training workspace
    shared/               API client, authentication, layouts and shared UI
```

## Local development

### Requirements

- Python 3.12
- Node.js and npm
- PostgreSQL database credentials

### Configure the backend

From the repository root, create the local environment file and a JWT signing key:

```bash
cp .env.example .env
python -c 'import secrets; print(secrets.token_hex(32))'
```

Set `DATABASE_URL` to the PostgreSQL database you intend to use and set `JWT_SECRET` to the generated value. Keep environment files private and out of version control. Settings load the repository `.env` and `backend/.env`; exported process environment variables take precedence. Check for duplicate or empty settings in `backend/.env` when changing values in the root file.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL or Supabase PostgreSQL connection string |
| `JWT_SECRET` | Private signing secret of at least 32 characters |
| `JWT_EXPIRE_MINUTES` | JWT lifetime; defaults to 480 minutes |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `TIMEZONE` | Application timezone; defaults to `Asia/Kolkata` |
| `GST_RATE` | Billing tax rate; defaults to 18 |
| `AI_ENABLED` | Enables optional Groq features when set to `true` |
| `GROQ_API_KEY` | Server-only Groq credential; never expose through a `VITE_` variable |
| `GROQ_MODEL` | Groq chat model name |

### Install dependencies and prepare the database

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m alembic upgrade head
```

`alembic upgrade head` changes the database schema. Confirm that `DATABASE_URL` points to the intended database before running it.

### Start the API and web client

In a terminal from `backend` with the virtual environment active:

```bash
python -m uvicorn app.main:app --reload
```

In another terminal from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/v1` to `http://127.0.0.1:8000`. To use a separately hosted API, set `VITE_API_BASE_URL` for the frontend and allow the frontend origin in backend `CORS_ORIGINS`.

The API health endpoint is `http://127.0.0.1:8000/health`; it checks database connectivity. In local mode, API documentation is at `http://127.0.0.1:8000/docs`.

### Build the web client

```bash
cd frontend
npm run build
```

## Deployment configuration

The live web client is hosted at [first-gear-odoo-hackathon-2026.vercel.app](https://first-gear-odoo-hackathon-2026.vercel.app). The frontend needs a reachable API URL through its Vercel environment configuration. The backend needs its own deployment with PostgreSQL connection settings, a private JWT signing secret and CORS configured for the deployed frontend origin. Optional Groq credentials belong only in the backend environment.

Do not put database credentials, JWT secrets or Groq keys in frontend environment variables, source control or client-side code.
