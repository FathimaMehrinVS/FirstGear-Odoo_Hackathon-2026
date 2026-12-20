# Module integration contracts

FirstGear runs as one FastAPI application. Frontend modules call its `/v1` API through the shared client; backend modules share SQLAlchemy sessions and call service functions within the same transaction when a workflow crosses modules.

## Request and data flow

```mermaid
sequenceDiagram
  participant UI as React role screen
  participant API as FastAPI route
  participant Auth as Role and record checks
  participant S as Domain service
  participant DB as PostgreSQL
  UI->>API: Authenticated JSON request
  API->>Auth: Resolve current account
  Auth-->>API: Role and linked profile
  API->>S: Validated operation
  S->>DB: Query or write in request transaction
  DB-->>S: Result
  S-->>API: Domain result
  API-->>UI: JSON response
```

## Cross-module dependencies

| Workflow | Owning APIs/services | Integration contract |
| --- | --- | --- |
| Enquiry → trial → learner | CRM, scheduling, enrollment, billing, auth | Staff creates and schedules. Assigned Instructor records trial outcome. Staff converts an eligible prospect with confirmed identity; the existing conversion service creates enrollment, invoice and optional licensing record transactionally. Activation uses the existing one-time invitation flow. |
| Regular lesson booking | scheduling, enrollment, instructors, fleet, billing | Learner chooses an active enrollment and time. Availability considers course requirements and instructor/vehicle availability. Scheduling owns conflict checks, idempotency and cancellation/move credit rules; extra charges go through billing. |
| Instructor outcomes | scheduling, learners, notifications | Only the assigned Instructor can complete a lesson and save skill ratings/feedback. Learner progress reads are restricted to the learner or an authorized school role. |
| Absence and reassignment | instructors, scheduling, fleet | Staff records an absence. Scheduling reassigns eligible future lessons or flags unresolved lessons; past outcomes remain attached to their original lesson. Vehicle recovery uses the shared allocator. |
| Owner reports | reports, billing, scheduling, fleet, licensing | Owner-only reports aggregate real payment, due, lesson-hour, vehicle-cost, conversion and test outcome data for the requested date range. |
| Assistant | assistant, role-scoped domain queries, optional Groq | The server maps the question to an allowed topic and retrieves only facts allowed for the caller. Groq receives the sanitized question and retrieved context, never a database connection or arbitrary SQL capability. |

## Shared service rules

- Routes use the request-scoped database session. Keep related service writes in one transaction and raise on failure so the dependency can roll back.
- Do not call the API over HTTP from another backend module. Call the owning service function and pass the current session.
- Keep authorization in backend dependencies and services. Frontend visibility is a usability layer, not a security boundary.
- Learners may see their own lessons, enrollments, credits, invoices, progress and licensing records. Instructors may see assigned lessons and manage their own availability. Staff performs routine operations. Owners retain configuration and read-only business oversight according to the [permission matrix](../final-integration/ROLE_PERMISSIONS.md).
- Use idempotency keys for retriable bookings, payments, trials, conversion handoffs and invitations where the endpoint contract requires them.
- PostgreSQL exclusion constraints protect instructor, learner and vehicle lesson overlaps. Do not replace them with a frontend-only availability check.

## Key handoffs

- CRM conversion and learner activation details: [Conversion workflow](../final-integration/CONVERSION_WORKFLOW.md).
- Endpoint methods, roles and example payloads: [API reference](API_REFERENCE.md) and [identity API contracts](../final-integration/API_CONTRACTS.md).
- Test commands and known evidence limits: [Testing](TESTING.md).

No shared migration or database write is implied by this document. Check the target environment's Alembic revision before applying schema changes.
