# Backend API contracts for staff conversion and learner activation

All routes use the `/v1` prefix. Protected calls use `Authorization: Bearer <access_token>`. Swagger/OpenAPI is available at `/docs` and `/openapi.json` when the application is not in production mode.

## CRM and trial operations

| Method | Path | Role | Purpose |
|---|---|---|---|
| `GET` | `/enquiries` | Owner, Staff | School-wide enquiry list/search |
| `POST` | `/enquiries` | Staff | Create enquiry; `email` is optional |
| `PATCH` | `/enquiries/{id}` | Staff | Update contact/follow-up fields, including valid email |
| `POST` | `/enquiries/{id}/trial` | Staff | Schedule trial; requires `Idempotency-Key` |
| `POST` | `/enquiries/{id}/convert` | Staff | Convert completed-trial prospect, accepting confirmed identity |
| `POST` | `/lessons/{id}/complete` | Assigned Instructor | Record ratings and complete lesson/trial |
| `POST` | `/lessons/{id}/no-show` | Assigned Instructor | Record no-show |

`EnquiryCreate` fields: `full_name` (2–120), `phone` (valid Indian mobile), optional `email` (up to 160, normalized lowercase), `source` (`call`, `walk_in`, `whatsapp`), optional `course_id`, and existing enquiry preference fields. Older enquiries can retain `email: null`.

`EnquiryUpdate` allows staff contact/follow-up fields, including `email`; unknown fields are rejected. Direct status advancement to `trial_scheduled`, `trial_done` or `converted` is rejected. Trial booking and assigned Instructor completion drive those transitions.

`TrialRequest`: timezone-aware `starts_at`, optional `prefers_female_instructor`, `date_of_birth`, and `pickup_address`. The route requires an 8–64 character `Idempotency-Key` header.

## Conversion schema

`POST /enquiries/{enquiry_id}/convert` accepts:

```json
{
  "full_name":"Asha Demo",
  "phone":"9876543210",
  "email":"asha@example.test",
  "course_id":3,
  "primary_instructor_id":7
}
```

All body fields are optional for backward compatibility; a valid email is required from the body, enquiry or linked prospect. `course_id` falls back to the enquiry. The route passes `identity={full_name, phone, email}` into the existing enrollment conversion transaction. Invalid email/phone: 422. Missing email: 422 `CONTACT_REQUIRED`. Identity conflict: 409. Trial not completed: 409 `INVALID_TRANSITION`. Unauthorized Owner/Instructor/Learner: 403.

Success (`201`):

```json
{
  "learner_id":42,
  "enrollment_id":18,
  "invoice_id":21,
  "licence_application_id":null,
  "activation_state":"pending",
  "balance":{"consumed":0,"booked":0,"remaining":20}
}
```

The same enquiry conversion is idempotent; retry returns the conversion receipt's IDs. PostgreSQL concurrent request serialization is based on row locks and the receipt key but has not yet been exercised by an isolated PostgreSQL race test.

## Invitation and activation schemas

### `POST /admin/invitations`

Staff may invite a linked, active, enrolled learner with matching email. Owner may invite Staff or Instructor, but cannot invite Learners. Header `Idempotency-Key` is required (8–64 characters).

```json
{"role":"learner","learner_id":42,"email":"asha@example.test"}
```

An Owner instructor invitation includes profile details; creating the pending User and Instructor profile happens in one transaction. This ensures that after activation the instructor passes `/auth/me` profile checks and can log in:

```json
{"role":"instructor","email":"instructor@example.test","full_name":"Alex Demo","instructor_profile":{"gender":"female","shift":"morning","hourly_rate":"850.00","can_teach_car":true,"can_teach_scooter":false}}
```

Initial response: `{"user_id":58,"state":"pending","token":"<one-time-token>"}`. A repeated request key returns pending state without returning the raw token. Reissuing with a new key invalidates the previous invitation. The token digest and expiry are stored; no email delivery integration exists.

### `POST /auth/activate`

```json
{"email":"asha@example.test","token":"<one-time-token>","password":"a privately chosen 12+ character password"}
```

Public one-time-token endpoint. The submitted email must match the invitation before the token is consumed. Password is at least 12 characters and no more than 72 UTF-8 bytes. Success is `{"state":"active"}`. Expired, revoked, used or mismatched-email links are rejected. Activation stores a bcrypt hash and updates linked conversion receipts for Learners; then the account authenticates through `POST /auth/login`.

## Related learner reads

Learners may read their own enrollment and balance, and their own invoices through `GET /invoices` and `GET /invoices/{invoice_id}`. The list endpoint ignores another learner's requested ID; detail lookup hides another learner's invoice as 404. Learners can book within their own active enrollment; scheduling/booking options are scoped to their identity.

## Owner and Staff permissions

| Operation | Owner | Staff | Instructor | Learner |
|---|---|---|---|---|
| Read enquiries/school schedule | Yes | Yes | Assigned lessons | Own lessons |
| Create/update enquiry | No | Yes | No | No |
| Schedule trial / convert | No | Yes | Complete assigned trial only | No |
| Book/cancel/reschedule regular lesson | Read only | Yes | No | Own eligible booking |
| Manage instructor absence | No | Yes | Manage own availability, not absence route | No |
| Invite learner | No | Yes | No | No |
| Complete assigned lesson | No | No | Yes | No |
| Read invoices | School-wide | School-wide | No | Own only |

Owner retains legitimate read-only oversight and separate administrative fleet/configuration operations. Routine staff tasks do not gain Owner mutation authority. Error codes follow the application envelope: 401 missing/invalid login, 403 role denied, 404 missing or hidden record, 409 transition/idempotency/identity conflict, 422 validation or missing contact, 503 unavailable dependency/database.

## Schema and frontend notes

The nullable `enquiries.email` field is represented by Alembic revision `0010_enquiry_email`, with `0011_merge_enquiry_and_parking` joining that revision and the parking-attempt migration. Confirm the current target database with `alembic current` before applying any migration; this document does not assert a particular remote database revision. The frontend supports enquiry email, confirmed conversion identity, invitation handoff and learner activation. See the [conversion workflow](CONVERSION_WORKFLOW.md) and [training API reference](../training/API_REFERENCE.md) for the implemented flow.
