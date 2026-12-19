# First Gear Front Office & Revenue

Member 1 owns the learner lifecycle, enquiries, enrollment, billing, parent view, and Road Rush game, along with the shared frontend platform.

## Current implementation

- React pages: `/enquiries`, `/learners`, `/learners/:id`, `/billing`, `/billing/invoices/:id`, `/p/:token`, and `/m/road-rush`.
- The frontend defaults to local mock mode in `frontend/.env.development`; the mock records are demo-only and are not persistent.
- The backend module folders contain the M1-owned SQLAlchemy models, Pydantic schemas, services, and routers. They depend on M2's `app.core` runtime and scheduler, and M3's migration and licensing modules.
- M1 domain tables: learners, enquiries, courses, enrollments, invoices, invoice items, payments, learner documents, practice questions, game sessions, and game answers. M3 owns migration generation.

## API surface

- `GET/POST /v1/enquiries`, `PATCH /v1/enquiries/{id}`
- `POST /v1/enquiries/{id}/trial`, `POST /v1/enquiries/{id}/convert`
- `GET /v1/courses`
- `GET/PATCH /v1/learners`, `GET /v1/learners/{id}`, `GET /v1/learners/{id}/history`
- `POST /v1/learners/{id}/parent-link`, public `GET /v1/parent/{token}`
- `POST /v1/enrollments`, `GET /v1/enrollments/{id}`, `GET /v1/enrollments/{id}/balance`, `POST /v1/enrollments/{id}/sign`
- `GET/POST /v1/invoices`, `GET /v1/invoices/{id}`, `POST /v1/invoices/{id}/payments`, `GET /v1/dues`
- `POST /v1/game/sessions`, `POST /v1/game/sessions/{id}/answers`, `POST /v1/game/sessions/{id}/finish`, `GET /v1/game/me/stats`, `GET /v1/game/leaderboard`

## Business rules

- Enquiry status follows `new → contacted → trial_scheduled → trial_done → converted`; `lost` requires a reason. Converted and lost are terminal states.
- Trial booking creates or reuses a prospect learner and delegates the slot booking to Training Operations.
- Conversion reuses the trial learner, checks the selected course's age requirement, snapshots the course price and lesson count, creates an invoice, and requests a licence application for licence courses in one transaction.
- Invoices store their totals. GST uses `Decimal` and `ROUND_HALF_UP`; CGST is rounded first and SGST is the remainder so the split equals total GST. Government fees are separate, zero-GST pass-through lines.
- Payment amount cannot exceed the invoice balance. `Idempotency-Key` prevents a retry from creating a second payment.
- Parent links are unguessable, read-only tokens. Learner list/detail access is scoped for learner and instructor roles.
- Game scoring is server-owned: correct +10, wrong −5 (score never below zero), +5 on each third consecutive correct answer, timeout 0, three lives, and one answer per question.

## Configuration and dependencies

- M2 owns `backend/app/core/**`, `main.py`, and `requirements.txt`.
- M2 provides `scheduling.service.book_lesson` for trial bookings.
- M3 owns `backend/app/models.py`, Alembic, shared seed runner, and licensing services.
- Demo pass-through RTO fees can be set with `FIRSTGEAR_GOVT_FEE_CAR_LICENCE` and `FIRSTGEAR_GOVT_FEE_TWO_WHEELER`. Defaults are zero and are not official fee quotes.
