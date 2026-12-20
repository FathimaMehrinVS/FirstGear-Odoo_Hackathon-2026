# Enquiry conversion and learner activation

## Current supported workflow

An enquiry may be created before the learner has an email. Staff can add or correct the email later. Trial scheduling copies the enquiry identity to the linked prospect. The assigned Instructor marks a started trial completed; this updates the enquiry to `trial_done`. Staff then confirms the learner name, Indian mobile number and valid email in the conversion request. The CRM route forwards that identity into the existing enrollment conversion service inside its current transaction. It creates the enrollment, invoice, optional licence application and conversion receipt; a failure rolls back the transaction. Repeating the same conversion returns the receipt rather than duplicating billing.

The learner account remains pending until Staff issues an invitation. The learner follows the one-time token flow and chooses a password. There is no temporary password and invitations are not automatically emailed.

```mermaid
sequenceDiagram
    actor Staff
    actor Instructor
    actor Learner
    participant API as FastAPI
    participant DB as PostgreSQL
    Staff->>API: POST enquiry (email optional)
    Staff->>API: POST trial
    API->>DB: Link prospect and reserve instructor/vehicle
    Instructor->>API: Complete assigned trial
    API->>DB: Save assessment and mark enquiry trial_done
    Staff->>API: Convert with confirmed identity
    API->>DB: Lock enquiry/prospect; enroll, invoice, receipt, commit once
    Staff->>API: Issue learner invitation
    API-->>Staff: One-time token
    Learner->>API: Activate with token + chosen password
    API->>DB: Consume token, hash password, activate receipt
    Learner->>API: Login and access own enrollment, credits, invoice, lessons
```

## Enquiry endpoints

All paths below are prefixed `/v1`. Protected endpoints require a bearer token.

### `POST /enquiries` — Staff only

Email is optional during registration, so older enquiries and early prospects remain valid.

```json
{
  "full_name": "Asha Demo",
  "phone": "9876543210",
  "email": "asha@example.test",
  "source": "call",
  "course_id": 3,
  "wants_trial": true
}
```

Email is trimmed and lowercased when supplied. Invalid format returns 422 `VALIDATION_ERROR`.

### `PATCH /enquiries/{id}` — Staff only

Staff can collect/correct the email later:

```json
{"email":"asha@example.test"}
```

If the enquiry is linked to an unactivated prospect, its email is synchronized. A linked login identity cannot be edited through CRM; account recovery must handle it.

### `POST /enquiries/{id}/trial` — Staff only

Requires `Idempotency-Key` (8–64 characters). Example:

```json
{"starts_at":"2027-02-10T09:00:00+05:30","date_of_birth":"2000-04-12","pickup_address":"Main gate"}
```

The endpoint links/creates a prospect and schedules an available Instructor and vehicle. A unique retry key returns the existing scheduled trial. Instructor completion with ratings changes the enquiry to `trial_done`; no-show/cancellation does not make it convertible.

## Conversion endpoint and schemas

### `POST /enquiries/{enquiry_id}/convert` — Staff only

The request accepts all fields below; only email is required if the confirmed enquiry/prospect already has no email. If a field is omitted, CRM uses the saved enquiry/contact value. The body rejects unknown fields.

```json
{
  "full_name": "Asha Demo",
  "phone": "9876543210",
  "email": "asha@example.test",
  "course_id": 3,
  "primary_instructor_id": 7
}
```

- `full_name`: optional, 2–120 characters.
- `phone`: optional, valid 10-digit Indian mobile (or `91` plus 10 digits).
- `email`: optional in the schema, but a valid email must resolve from the request, enquiry or linked prospect before conversion.
- `course_id`: optional; defaults to the enquiry course.
- `primary_instructor_id`: optional enrollment assignment.

Missing email returns 422 `CONTACT_REQUIRED`; malformed email/phone returns 422 validation error; identity collision returns 409 `ACCOUNT_CONFLICT` or `DUPLICATE_LEARNER`; incomplete or uncompleted trial returns 409 `INVALID_TRANSITION`; non-Staff receives 403. Success is HTTP 201 with:

```json
{
  "learner_id": 42,
  "enrollment_id": 18,
  "invoice_id": 21,
  "licence_application_id": null,
  "activation_state": "pending",
  "balance": {"consumed": 0, "booked": 0, "remaining": 20}
}
```

The transaction locks the enquiry and prospect, checks a completed linked trial and uniqueness, calls the existing `activate_and_enroll(..., identity={"full_name": ..., "phone": ..., "email": ...})`, updates enquiry status and commits once. The conversion receipt is keyed by enquiry; retries return stable record IDs and do not create a second invoice. PostgreSQL concurrent-request behavior still needs a PostgreSQL race test; SQLite cannot prove row-lock behavior.

## Learner invitation and activation

### `POST /admin/invitations` — Staff may invite learners

Header `Idempotency-Key` is required (8–64 characters). Learner must be linked, active and enrolled, with matching email.

```json
{"role":"learner","learner_id":42,"email":"asha@example.test"}
```

First response: `{"user_id":58,"state":"pending","token":"<one-time-token>"}`. The raw token is returned only once; storage contains its digest and expiry. Reusing a key does not reveal the token again. A fresh key reissues and invalidates the prior grant. Owner is not allowed to invite learners. Invitation issuance does not email the token.

### `POST /auth/activate` — public token possession

```json
{"token":"<one-time-token>","password":"A privately chosen password of 12+ characters"}
```

Password must be at least 12 characters and at most 72 UTF-8 bytes. Success: `{"state":"active"}`. The token is consumed once; expired, replaced or reused tokens are rejected. The password is bcrypt-hashed. Related conversion receipts change to `active` in the same activation commit. The learner can then call `POST /auth/login` and `GET /auth/me`.

Learner invoice reads are scoped to the authenticated learner: `GET /invoices` ignores a supplied other learner ID and `GET /invoices/{id}` returns 404 for someone else's invoice. Enrollment, balance and lesson booking are likewise self-scoped.

## Verification notes

The workflow uses the existing nullable enquiry email field and conversion receipt migration chain. The UI collects optional enquiry email, confirms identity during conversion, presents one-time invitation links, and lets the invited learner set a password. Check current database migration state with `alembic current`; do not infer remote schema state from the local migration files.

Automated tests cover SQLite API/service cases including expiry, replay, identity conflicts, rollback and role denials. PostgreSQL locking/exclusion behavior and full browser rehearsal remain separate checks; see [training testing](../training/TESTING.md). Invitation delivery by email is not implemented: staff must use the existing secure handoff flow for the one-time link.
