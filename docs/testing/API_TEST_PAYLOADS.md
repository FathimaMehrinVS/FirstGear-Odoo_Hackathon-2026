# API payloads for the seeded workflow

Use Swagger at `http://127.0.0.1:8000/docs`. The synthetic data is now seeded in Supabase and the live API login was verified for all four roles. Use IDs returned by the API for current records; do not guess IDs.

## Login and role checks

`POST /v1/auth/login`

```json
{"email":"staff@demo.test","password":"First Gear-123"}
```

Use the returned access token with Swagger's **Authorize** button. Regular local seed-created accounts use `First Gear-123` by default; the guarded workflow seed requires `FIRSTGEAR_DEMO_PASSWORD` to be set explicitly to that value. Reseeding preserves existing passwords. The previously applied Supabase dataset still uses `preview123` until its demo account hashes are reset. Check `GET /v1/auth/me` after login to confirm the role.

## Booking and cancellation

1. `GET /v1/scheduling/enrollments` returns active enrollments visible to the logged-in role.
2. `GET /v1/availability?enrollment_id=<id>&date=<future YYYY-MM-DD>` returns available 15-minute slots.
3. `POST /v1/lessons` with a unique `Idempotency-Key` header:

```json
{
  "enrollment_id": 1,
  "starts_at": "<future ISO-8601 timestamp returned by availability>",
  "instructor_id": 1,
  "vehicle_id": 1
}
```

4. Retry the same request with the same key; the original lesson should be returned. Reuse the key for different details and expect `409 IDEMPOTENCY_CONFLICT`.
5. Cancel a lesson with `POST /v1/lessons/{lesson_id}/cancel` and `{"reason":"Demo cancellation"}`. Cancellation inside three hours is late; cancellation earlier than that does not consume a course lesson.

## Rescheduling

`PATCH /v1/lessons/{lesson_id}/reschedule`; use a fresh available slot and the lesson's current `version`:

```json
{
  "starts_at": "<another future ISO-8601 availability slot>",
  "instructor_id": 1,
  "vehicle_id": 1,
  "version": 1
}
```

Only future lessons at least three hours away can move. A stale version returns `409 STALE_VERSION`.

## Payments

`POST /v1/invoices/{invoice_id}/payments`, with a unique `Idempotency-Key` header at least eight characters long:

```json
{"amount":"500.00","method":"upi","reference_no":"DEMO-UPI-001"}
```

The API rejects overpayment and rejects a void invoice. Repeat the same key and same payment to verify idempotency.

## Licensing

`GET /v1/licences` lists applications visible to the role. Office roles may create an application with `POST /v1/licences/enrollments/{enrollment_id}` only for an active enrollment whose course includes licensing. To issue an LL, use `PATCH /v1/licences/{application_id}/issue` with `{"number":"DEMO-LL-001","issued_on":"<date not in the future>"}`. The seeded applications are at `docs_collected`; no licensing test attempts are seeded.

## Seed-created workflow views

Use `GET /v1/lessons` for 15 completed lessons and 11 scheduled lessons (5 regular bookings and 6 trials). The 15 completed lessons each have one skill rating. Two instructor absence records overlap two of the upcoming lessons and invoke reassignment. Use `/v1/instructors`, `/v1/learners`, `/v1/enquiries`, `/v1/invoices`, and `/v1/licences` to locate related records. Role permissions still apply.
