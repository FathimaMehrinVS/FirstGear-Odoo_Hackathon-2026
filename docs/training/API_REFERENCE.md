# HTTP examples

Run from backend with python -m uvicorn app.main:app --no-access-log. Swagger is at /docs.

* GET /health runs SELECT 1. Expect 200 with {"status":"ok"} or 503 DB_UNAVAILABLE.
* POST /v1/auth/login accepts {"email":"person@example.com","password":"example-only"}. Use the returned access_token as a Bearer token.
* GET /v1/auth/me returns the signed-in user, role and linked profile IDs. Disabled users receive 401. Send Authorization on all protected requests.
## Instructor roster
Owner POST /v1/instructors with {"user_id":7,"gender":"other","shift":"both","hourly_rate":125}. Staff and owners GET /v1/instructors. Morning ends at 13:00 and evening ends at 20:00.
## Booking and availability
GET /v1/availability?enrollment_id=1&date=2035-01-02 then POST /v1/lessons with Idempotency-Key header and {"enrollment_id":1,"starts_at":"2035-01-02T07:00:00+05:30","instructor_id":1,"vehicle_id":1}. Staff, owners and the linked learner can book.
