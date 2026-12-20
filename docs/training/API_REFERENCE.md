# FirstGear M2 API

## Assistant role and read-only contract

`GET /v1/assistant/status` and `POST /v1/assistant/chat` require an authenticated bearer session. Suggestions and answers depend on role. Learners see only their own lessons and learner-safe package information; instructors see assigned lessons; staff and owners can receive school-wide scheduling summaries. Assistant chat does not perform record mutations. Invalid or expired tokens are rejected by authentication middleware. Tests verify denied sessions, role-scoped schedules and unchanged database counts after requests asking for destructive actions.

All examples use the path shown, JSON bodies and school times in Asia/Kolkata. IDs and responses are illustrative. Send `Authorization: Bearer <access_token>` on protected calls. O = owner, S = staff, I = instructor, L = learner. All = any of these signed-in roles. Success is 200 unless stated. All lesson mutations below return the lesson object shown under Booking.

## Runtime, users and roster

| Method and example path | Access | Body | Example response |
| --- | --- | --- | --- |
| GET /health | Public | — | `{"status":"ok"}` |
| POST /v1/auth/login | Public | `{"email":"user@example.org","password":"example-only"}` | `{"access_token":"<token>","token_type":"bearer"}` |
| GET /v1/auth/me | All | — | `{"id":4,"full_name":"Alex","email":"user@example.org","role":"learner","learner_id":2,"instructor_id":null}` |
| POST /v1/instructors | O | `{"user_id":7,"gender":"female","shift":"morning","hourly_rate":125,"can_teach_scooter":false}` | 201 `{"id":3}` |
| GET /v1/instructors | O S | — | `[{"id":3,"full_name":"Sam","shift":"morning","gender":"female","can_teach_car":true,"can_teach_scooter":false}]` |
| POST /v1/instructors/3/absences | O S | `{"starts_at":"2035-01-02T06:00:00+05:30","ends_at":"2035-01-02T13:00:00+05:30","reason":"Leave"}` | `{"reassigned":[12],"needs_attention":[13]}` |
| GET /v1/instructors/me/today | I | — | Array of assigned lessons, e.g. `[]` |
| GET /v1/instructors/me/availability | I | — | `{"version":0,"weekly":[],"overrides":[]}` |
| PUT /v1/instructors/me/availability | I | See availability below | Updated rules and incremented version |

Login accepts a nonempty email up to 160 characters and password up to 72 characters (bcrypt validation limits it to 72 bytes). Tokens default to eight hours. An instructor needs an active instructor account, one unique profile, nonnegative hourly rate, gender female/male/other and shift morning/evening/both. Both vehicle qualifications default to true and at least one is required. Absences require aware timestamps, a positive interval and an optional reason up to 200 characters.

Availability updates are instructor self-service only; the authenticated account determines the profile. Send the latest `version` returned by GET. Each weekday is Monday=0 through Sunday=6 and may occur once. Windows and breaks use local `HH:MM` values, must fit 06:00–20:00, and cannot overlap; each break must be inside a window. A date override uses `YYYY-MM-DD`; set `closed:true` for a holiday with no windows/breaks, or provide at least one window. Existing future booked lessons must remain covered. A stale version or booking conflict returns 409. Unconfigured weekdays continue using the profile's morning/evening/both shift.

```json
{"version":0,"weekly":[{"weekday":1,"windows":[{"start":"08:00","end":"12:00"}],"breaks":[{"start":"10:00","end":"10:30"}]}],"overrides":[{"date":"2035-01-03","closed":true,"windows":[],"breaks":[]}]}
```

## Booking

| Method and example path | Access | Body | Example result |
| --- | --- | --- | --- |
| GET /v1/availability?enrollment_id=1&date=2035-01-02 | O S L | — | `[{"starts_at":"2035-01-02T07:00:00+05:30","instructor_ids":[3],"vehicle_ids":[5]}]` |
| GET /v1/lessons?date=2035-01-02&instructor_id=3&vehicle_id=5&learner_id=2 | All | — | Array of lesson objects. All filters optional. I sees assigned rows, L sees own rows |
| POST /v1/lessons | O S L | See below; instructor and vehicle IDs are optional, with optional `preferred_instructor_ids` | Scheduled lesson |
| PATCH /v1/lessons/12/reschedule | O S L | `{"version":1,"starts_at":"2035-01-02T09:00:00+05:30","preferred_instructor_ids":[3]}` | Lesson with allocated resources and version 2 |
| POST /v1/lessons/12/cancel | O S L | `{"reason":"Unavailable"}` or `{}` | Lesson with status cancelled or late_cancelled |
| GET /v1/enrollments/1/lesson-balance | O S L | — | `{"consumed":2,"booked":1,"remaining":17}` |

Example request and response

```http
POST /v1/lessons
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: booking-example-01

{"enrollment_id":1,"starts_at":"2035-01-02T07:00:00+05:30","preferred_instructor_ids":[3]}
```

```json
{"id":12,"enrollment_id":1,"learner_id":2,"instructor_id":3,"vehicle_id":5,"lesson_type":"course","status":"scheduled","version":1,"needs_attention":false,"starts_at":"2035-01-02T01:30:00Z","ends_at":"2035-01-02T02:15:00Z"}
```

Use a fresh key of 1–64 characters per new booking. Reuse it for a retry with the same actor, enrollment and unchanged slot. A different slot with that key conflicts. Use a future quarter-hour start with a UTC offset. Instructor/vehicle IDs may be selected explicitly; otherwise the shared allocator chooses available qualified resources, ranking `preferred_instructor_ids` first and using stable ID ordering for ties. Course duration must fit 06:00–20:00 and the instructor's shift (split at 13:00). Learners can book or change only their own active enrollments. The allocator checks all three resources again when writing.

A cancellation before the lesson starts and less than three hours out consumes credit. Exactly three hours restores credit. The reason is optional up to 200 characters. Moves require the current version and at least three hours until the original start. Only course lessons count against a package. Extra and refresher bookings call billing.

## Outcomes and help

| Method and example path | Access | Body | Example result |
| --- | --- | --- | --- |
| GET /v1/skills?vehicle_type=car | All | — | `[{"id":1,"name":"Parking","code":"P","vehicle_type":"car","sort_order":0}]` |
| POST /v1/lessons/12/complete | I | `{"ratings":{"1":4},"remarks":"Check mirrors"}` | Lesson with status completed |
| POST /v1/lessons/12/no-show | I | — | Lesson with status no_show |
| GET /v1/learners/2/progress | O S, assigned I, self L | — | `[{"skill_id":1,"name":"Parking","rating":4,"trend":1,"remarks":"Check mirrors","date":"2035-01-02T01:30:00Z"}]` |
| GET /v1/assistant/status | All | — | `{"mode":"rules","ai_enabled":false}` |
| POST /v1/assistant/chat | All | `{"message":"Cancellation rules"}` | `{"answer":"Cancelling less than three hours before the start uses a lesson.","source":"Training rules","suggestions":["Cancellation rules"],"actions":[]}` |

Only the assigned active instructor can close a scheduled lesson once it starts. Provide at least one vehicle-compatible skill rated 1–5, plus optional remarks up to 1,000 characters. The skills filter is optional. Lesson views include `instructor_label` and `vehicle_label` for the authorized lesson row. Completion and no-show create deduplicated learner notifications in the same transaction as the status change. Progress returns the latest score per skill and its change from the prior score, or null for a first score. Learners can read only their own progress. Chat accepts 1–500 characters. Suggestions depend on role. Learners can ask about remaining lessons, the next lesson and weakest skill. Staff and owners can ask about lessons needing attention.

## Error handling

```json
{"status":409,"code":"VEHICLE_BUSY","message":"Vehicle busy","timestamp":"2035-01-01T10:00:00+00:00"}
```

| Status | Codes and action |
| --- | --- |
| 401 | UNAUTHORIZED — sign in again |
| 403 | FORBIDDEN — check role and lesson assignment |
| 404 | NOT_FOUND — verify the ID and ownership |
| 409 | INSTRUCTOR_BUSY, LEARNER_BUSY, VEHICLE_BUSY, VEHICLE_UNAVAILABLE — reload availability |
| 409 | STALE_VERSION, INVALID_TRANSITION, IDEMPOTENCY_CONFLICT, CONFLICT — refresh state and check the original request |
| 422 | VALIDATION_ERROR, INVALID_INSTRUCTOR, OUTSIDE_HOURS, OUTSIDE_SHIFT, VEHICLE_TYPE_MISMATCH, INVALID_SKILL — correct input |
| 503 | DB_UNAVAILABLE or BILLING_UNAVAILABLE — verify the database or billing module |
| 500 | INTERNAL_ERROR — inspect server diagnostics without sharing credentials |

Other HTTP errors can use HTTP_ERROR. The response middleware adds X-Request-ID to handled responses.
## M1 trial handoff

Staff or owner POST /v1/enquiries/1/trial with an `Idempotency-Key` header (8–64 characters) and {"starts_at":"2035-01-02T09:00:00+05:30","date_of_birth":"1999-01-01"}. A 201 response supplies lesson_id. Reuse the key only to replay that same open attempt; after cancellation or no-show, use a new key. Staff can cancel a scheduled trial through POST /v1/lessons/{lesson_id}/cancel. The assigned instructor can record no-show through POST /v1/lessons/{lesson_id}/no-show or complete it once it starts. Cancellation and no-show reopen the enquiry as contacted and preserve the lesson. Completing a trial advances the enquiry to trial_done, after which staff can convert it. Trials do not consume course credits or create charges.
## Enrollment selection

GET /v1/scheduling/enrollments accepts staff, owners and learners. Example response: [{"id":1,"learner":"Ravi","course":"Car Learner"}]. Only active enrollments for non-deleted learners are returned. Learner accounts are scoped by authenticated user ID. No phone numbers or financial records are returned.
## Instructor management
Owner GET /v1/instructors/unassigned returns an array of available accounts with id and full_name. Registration and absence payloads use the existing instructor endpoints.
## Training seed data
No HTTP seed endpoint. Use the roster and skills endpoints after the coordinated seed run.

## Integrated access and failure handling

All protected requests reload the account. Missing, disabled or deleted accounts get 401. A deleted learner profile or missing/inactive instructor profile prevents protected access with 403. Progress requests outside the learner or instructor scope return 404. An instructor needs at least one lesson for that learner, including historical assignments. Progress is a latest-score summary with a change value, not a chronological feed.

Booking and moves recheck M3 availability within the transaction. A missing lesson table can cause 503 SCHEDULING_UNAVAILABLE from fleet. Refresh the grid after conflicts. At exactly three hours cancellation is early. The same three-hour minimum on moves is an implementation assumption pending original specification review. The public health query tests connectivity only. Production disables the interactive docs and OpenAPI schema.
## Final integration · M2 additions on main

Use /v1 before every path below. Responses are JSON. Invitations and parent URLs are private bearer credentials. Never log them or persist them in browser history or query caches.

| Method and path | Access and example | Result |
|---|---|---|
| POST /admin/invitations | Owner for staff or instructor with role, email and full_name. Staff or owner for learner with role, email and learner_id. Send Idempotency-Key of 8–64 characters | Pending user_id and token on first issuance. Retry returns state only. New key rotates an outstanding invite |
| POST /auth/activate | Public with token and password of 12+ characters and at most 72 UTF-8 bytes | Active state. Sign in separately. Invalid, expired or used tokens return 404 |
| PATCH /admin/users/{uid} | Owner with {"is_active":false} | Revokes pending grant and denies future protected requests for disabled account |
| PATCH /admin/courses/{cid} | Owner with {"price":"7500.00","lesson_minutes":45,"lesson_count":20} | Future price and lesson count. Existing enrollment snapshot remains. Duration is read live by scheduling. Hourly courses require 60 minutes and null count |
| DELETE /learners/{id}/parent-link | Staff or owner | 204. POST to the same path replaces existing links for 24 hours. Read via GET /parent/{token} |
| GET /notifications | Signed-in recipient, optional limit and offset | Own in-app messages only |
| PATCH /notifications/{nid}/read | Recipient | Marks a message read. Other accounts get 404 |
| GET /reports/operations | Staff and owner | Counts of enquiries, active enrollments and attention flags |
| GET /reports/summary?from=2026-12-01&to=2026-12-31 | Owner | Inclusive school dates. Payment collections by course, current total dues, completed teaching hours, estimated compensation at current rates, vehicle costs, conversion and test pass percentages. Null percentage means no sample |
| GET /learners/me/dashboard | Learner | Lessons, progress and active enrollment balances |
| POST /licences/enrollments/{eid} | Staff | Creates or returns an included licence application. CRM also creates it on applicable conversion |
| GET /licences | Staff/Owner school-wide; Learner self-scoped | Stages, eligibility, expiry, attempt history and warning in last 14 days |
| PATCH /licences/{aid}/stage | Staff | Moves document collection/application through allowed next stage |
| PATCH /licences/{aid}/issue | Staff with number and issued_on date | Records issue once. Eligibility starts on day 30, expiry after six calendar months |
| POST /licences/{aid}/attempts | Staff with starts_at including UTC offset and Idempotency-Key | Returns attempt_id, vehicle_id, lesson_id and result. Uses school hours, course duration and training-history preference |
| PATCH /licences/{aid}/attempts/{tid} | Staff with {"result":"passed"} or failed after test starts | Records result once. Failure permits another attempt inside validity |

Login and activation share a 20-request per minute per client process limit (429) and 8192-byte body limit (413). Manual POST /invoices now requires a matching active enrollment and a single correct course fee. Refresher and extra charges are server-generated. Early cancellation of an already paid charge returns 409 if a refund would be required. No automatic refund is issued.
## Access policy and credit quote

Parent sharing is disabled by default. Both generation and viewing require PARENT_LINKS_ENABLED=true after scope review. Revoke remains available. Only newly issued grants work. Parent summaries omit dues and provide no invoice rows. Do not use the legacy parent_token returned by the old CRM conversion. M3 must remove the financial display before enabling the parent screen.

GET /v1/enrollments/{enrollment_id}/credit-snapshot lets staff, owners and the enrolled learner preview the next booking. Returns consumed, booked, remaining, kind (course, extra or refresher) and price including tax. A quote does not reserve a credit. M1 must recheck inside the booking transaction and obtain confirmation for changed charges.


## Workspace additions

| Method and path | Access and input | Result |
|---|---|---|
| PATCH /v1/auth/me | Signed in, full_name and optional phone | Account display details. Official learner and instructor records stay separate. |
| POST /v1/auth/password | Signed in, current_password and password | Signs out existing sessions. Wrong current password returns 403. |
| POST /v1/admin/recovery | Owner, current_password and another active account email | One-time recovery token, valid 24 hours. Verify identity before private handoff. |
| POST /v1/auth/reset | Recovery token and password | A used or invalid code returns 404. Use at least 12 characters and at most 72 bytes. |
| GET /v1/notifications | Signed in, offset and limit | Personal inbox. PATCH /v1/notifications/{id}/read marks a message read. |
| GET /v1/parent-sharing | Staff or owner | Returns enabled. POST or DELETE /v1/learners/{id}/parent-link creates or revokes access. |
| GET /v1/parent/{token} | Valid link | Progress, schedule and licence stage. No invoice amounts. |

GET /v1/assistant/status returns mode, ai_enabled and role-specific suggestions. Learners receive “My upcoming classes”; instructors receive prompts about their assigned lessons; staff and owners receive office-wide prompts. POST /v1/assistant/chat accepts a message of 1–500 characters. Each answer includes mode, source, suggestions and answer. The server first maps the question to a permitted topic, retrieves matching facts using role-scoped database queries, then may send only those facts plus the sanitized question to Groq for grounded wording. If Groq is unavailable, a deterministic answer from the same database result is returned. “My upcoming classes” returns up to five future scheduled lessons for the authenticated learner only. “My next lesson” and today’s schedule are scoped by the authenticated learner or assigned instructor; office roles see school scheduling summaries. School totals are office-only. Learner package and fee questions always use the current learner.
