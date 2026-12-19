# HTTP examples

Run from backend with python -m uvicorn app.main:app --no-access-log. Swagger is at /docs.

* GET /health runs SELECT 1. Expect 200 with {"status":"ok"} or 503 DB_UNAVAILABLE.
* POST /v1/auth/login accepts {"email":"person@example.com","password":"example-only"}. Use the returned access_token as a Bearer token.
* GET /v1/auth/me returns the signed-in user, role and linked profile IDs. Disabled users receive 401. Send Authorization on all protected requests.
## Instructor roster
Owner POST /v1/instructors with {"user_id":7,"gender":"other","shift":"both","hourly_rate":125}. Staff and owners GET /v1/instructors. Morning ends at 13:00 and evening ends at 20:00.
## Booking and availability
GET /v1/availability?enrollment_id=1&date=2035-01-02 then POST /v1/lessons with Idempotency-Key header and {"enrollment_id":1,"starts_at":"2035-01-02T07:00:00+05:30","instructor_id":1,"vehicle_id":1}. Staff, owners and the linked learner can book.
## Lesson changes
GET /v1/lessons?date=2035-01-02 and GET /v1/enrollments/1/lesson-balance. POST /v1/lessons/1/cancel with {} or PATCH /v1/lessons/1/reschedule with {"version":1,"instructor_id":1,"vehicle_id":2,"starts_at":"2035-01-02T09:00:00+05:30"}.
## Progress
Instructor GET /v1/instructors/me/today and GET /v1/skills?vehicle_type=car. POST /v1/lessons/1/complete with {"ratings":{"1":4},"remarks":"Check mirrors"} or POST /v1/lessons/1/no-show. GET /v1/learners/1/progress returns skill summaries.
## Absences
Staff or owner POST /v1/instructors/1/absences with {"starts_at":"2035-01-02T06:00:00+05:30","ends_at":"2035-01-02T13:00:00+05:30"}. Response separates reassigned IDs from flagged IDs.
## Browser session
Browser /login sends the login request above then calls /v1/auth/me. A 401 clears the session.
## Training screens
Mount /schedule, /m/home and /m/today from routes.tsx. Example: select an enrollment and date, then choose a returned slot. Completion UI records one skill per lesson.
## Training help
GET /v1/assistant/status and POST /v1/assistant/chat with {"message":"Lessons left"}. Other topics include next lesson, weakest skill, cancellation and staff attention count.
