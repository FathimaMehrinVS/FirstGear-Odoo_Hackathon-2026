# FirstGear M2 API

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

Login accepts a nonempty email up to 160 characters and password up to 72 characters (bcrypt validation limits it to 72 bytes). Tokens default to eight hours. An instructor needs an active instructor account, one unique profile, nonnegative hourly rate, gender female/male/other and shift morning/evening/both. Both vehicle qualifications default to true and at least one is required. Absences require aware timestamps, a positive interval and an optional reason up to 200 characters.

## Booking

| Method and example path | Access | Body | Example result |
| --- | --- | --- | --- |
| GET /v1/availability?enrollment_id=1&date=2035-01-02 | O S L | — | `[{"starts_at":"2035-01-02T07:00:00+05:30","instructor_ids":[3],"vehicle_ids":[5]}]` |
| GET /v1/lessons?date=2035-01-02&instructor_id=3&vehicle_id=5&learner_id=2 | All | — | Array of lesson objects. All filters optional. I sees assigned rows, L sees own rows |
| POST /v1/lessons | O S L | See below | Scheduled lesson |
| PATCH /v1/lessons/12/reschedule | O S L | `{"version":1,"starts_at":"2035-01-02T09:00:00+05:30","instructor_id":3,"vehicle_id":5}` | Lesson with new times and version 2 |
| POST /v1/lessons/12/cancel | O S L | `{"reason":"Unavailable"}` or `{}` | Lesson with status cancelled or late_cancelled |
| GET /v1/enrollments/1/lesson-balance | O S L | — | `{"consumed":2,"booked":1,"remaining":17}` |

Example request and response

```http
POST /v1/lessons
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: booking-example-01

{"enrollment_id":1,"instructor_id":3,"vehicle_id":5,"starts_at":"2035-01-02T07:00:00+05:30"}
```

```json
{"id":12,"enrollment_id":1,"learner_id":2,"instructor_id":3,"vehicle_id":5,"lesson_type":"course","status":"scheduled","version":1,"needs_attention":false,"starts_at":"2035-01-02T01:30:00Z","ends_at":"2035-01-02T02:15:00Z"}
```

Use a fresh key of 1–64 characters per new booking. Reuse it for a retry with the same actor, enrollment and unchanged slot. A different slot with that key conflicts. Use a future quarter-hour start with a UTC offset. Course duration must fit 06:00–20:00 and the instructor's shift (split at 13:00). Learners can book or change only their own active enrollments. The service checks all three resources again when writing.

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

Only the assigned active instructor can close a scheduled lesson once it starts. Provide at least one vehicle-compatible skill rated 1–5, plus optional remarks up to 1,000 characters. The skills filter is optional. Progress returns the latest score per skill and its change from the prior score, or null for a first score. Learners can read only their own progress. Chat accepts 1–500 characters. Suggestions depend on role. Learners can ask about remaining lessons, the next lesson and weakest skill. Staff and owners can ask about lessons needing attention.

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

Staff or owner POST /v1/enquiries/1/trial with {"starts_at":"2035-01-02T09:00:00+05:30","date_of_birth":"1999-01-01"}. A 201 response supplies lesson_id. The assigned instructor uses the same complete or no-show endpoint as an enrolled lesson once it starts. Completing a trial advances the linked scheduled enquiry to trial_done. Staff can then POST /v1/enquiries/1/convert with {}. No-show does not enable conversion. Public trial moves and cancellation remain unsupported.
## Enrollment selection

GET /v1/scheduling/enrollments accepts staff, owners and learners. Example response: [{"id":1,"learner":"Ravi","course":"Car Learner"}]. Only active enrollments for non-deleted learners are returned. Learner accounts are scoped by authenticated user ID. No phone numbers or financial records are returned.
## Instructor management
Owner GET /v1/instructors/unassigned returns an array of available accounts with id and full_name. Registration and absence payloads use the existing instructor endpoints.
## Training seed data
No HTTP seed endpoint. Use the roster and skills endpoints after the coordinated seed run.

## Integrated access and failure handling

All protected requests reload the account. Missing, disabled or deleted accounts get 401. A deleted learner profile or missing/inactive instructor profile prevents protected access with 403. Progress requests outside the learner or instructor scope return 404. An instructor needs at least one lesson for that learner, including historical assignments. Progress is a latest-score summary with a change value, not a chronological feed.

Booking and moves recheck M3 availability within the transaction. A missing lesson table can cause 503 SCHEDULING_UNAVAILABLE from fleet. Refresh the grid after conflicts. At exactly three hours cancellation is early. The same three-hour minimum on moves is an implementation assumption pending original specification review. The public health query tests connectivity only. Production disables the interactive docs and OpenAPI schema.
