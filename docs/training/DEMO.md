# FirstGear | How to test and present the merged app

19 December 2026 · Integration commit e395d6b · Private PostgreSQL demo

Open [Login](http://127.0.0.1:5183/login), [Health](http://127.0.0.1:8023/health) and [Swagger](http://127.0.0.1:8023/docs). Use this exact browser origin. For restart commands see [Testing](TESTING.md#local-postgresql-preview). Regular local demo seed accounts use `First Gear-123`; the guarded workflow seed requires setting `FIRSTGEAR_DEMO_PASSWORD` to that value explicitly. Reseeding does not change existing account passwords; the previously applied Supabase demo accounts still use `preview123` until their hashes are manually updated. Sign out between roles or use separate browser profiles.

| Account | Start here | Demonstrate |
|---|---|---|
| staff@demo.test | /overview | Enquiries, learners, billing and schedule |
| owner@demo.test | /schedule | Instructor management and access to fleet through Swagger |
| instructor@demo.test | /m/today | Assigned lessons, completion and feedback |
| learner@demo.test | /m/home | Personal lessons, booking, progress and assistant |

## Five-minute presentation

Use the prepared learner for an uninterrupted demo. New enquiries require a real trial start before completion. India time applies throughout. The three prepared lessons are for enrollment 4 on 19 December at 07:00, 20 December at 10:00 and 21 December at 12:00. They do not roll forward automatically.

1. **Staff, one minute.** Open /schedule and select Demo Learner and Car Learner. The learner bought 20 lessons of 45 minutes. Three initial reservations leave 17 available. Select a future date at least two days away and a free slot. Choose the instructor and vehicle offered. Book once and verify one new lesson and a decrease of one credit. The school reserves teaching time, an instructor and a vehicle together.
2. **Learner, one minute.** On /m/home find that new reservation. Move it to a different available time. Check the old slot is free and credit unchanged. Cancel the moved booking more than three hours before its start. Refresh and check the original balance returns. Leave the prepared lessons untouched. Ask the assistant “Cancellation rules”. It uses fixed rules. Exactly three hours qualifies for a refund of credit, less than three hours consumes it.
3. **Instructor, one minute.** Open /m/today. On 19 December the 07:00 lesson is the prepared example. Once started, record a compatible car skill from 1 to 5, add a short remark and complete it. This action changes the record permanently. On later dates arrange a lesson for today with Instructor Demo and wait for the start. An empty My Day is expected on dates without assignments.
4. **Learner, one minute.** Return to /m/home. Check the completed lesson and latest skill score. A trend needs a second completed rating for the same skill. Ask about the next lesson. Try /schedule and confirm the staff board stays protected. The learner API must deny GET /v1/invoices with 403.
5. **Owner, one minute.** Open /schedule and review instructors and shifts. The unassigned list starts empty because accounts are linked. For an optional final test mark an absence covering a disposable future booking. Check the lesson moves to a qualified substitute or appears under needs attention. Avoid changing the instructor used for the main demo.

## Rehearse the full front-office flow

| Step | Action | Expected result |
|---|---|---|
| Enquiry | Staff opens /enquiries. Use a fictional name, unique test phone, call source, Gate 2 pickup, adult birth date and Car Learner. | One enquiry, no paid package yet |
| Trial | Choose a future quarter-hour within school hours. Record the assigned instructor. | Scheduled trial with resources and no enrollment. Early conversion returns 409 |
| Outcome | Assigned instructor completes after the start with a car skill. | Enquiry reaches trial_done. No-show does not qualify |
| Conversion | Staff converts once and opens /learners and /billing. | Same learner, 20 credits and an invoice of INR 8,850 at the seeded 18% tax |
| Payment | Record a simulated INR 250.25 UPI payment on that invoice. | INR 8,599.75 due. Retry only with the same idempotency key |
| Scheduling | Find the newly active enrollment in /schedule. Book, move and cancel early. | 20 → 19 → 19 → 20. A stale move returns 409 |

Trial allocation can select a seeded instructor other than Instructor Demo. Use an authorized account for that instructor or demonstrate the tested result separately. Conversion does not guarantee a linked login. The prepared learner is a different account. Never change system time, manually mark a trial done or edit shared records for a presentation.

## API checks and failure cases

Use the local Swagger page if a screen is unavailable. POST /v1/auth/login with the demo email and password, then use Authorize with the returned bearer token. Never project the token, paste it in chat or save it in notes. See [API examples](API_REFERENCE.md) for request bodies.

- GET /v1/scheduling/enrollments → GET /v1/availability with enrollment_id and date → POST /v1/lessons with an Idempotency-Key. Repeating the same request must return the same lesson ID. A different learner cannot use this enrollment.
- As staff, inspect GET /v1/vehicles. In an isolated rehearsal only, take a spare vehicle out of service and query availability again. It should disappear. Restore its original status. Existing bookings do not automatically move.
- Check duplicate bookings using [the race test](TESTING.md). Each resource must produce one success and one conflict. Back-to-back bookings are legal. Test late cancellation on disposable data only.
- For extra lessons, refresher charges, rollback, incorrect ratings, parent access and no-substitute cases, use the automated tests in TESTING.md. Avoid creating 20 manual bookings during a presentation.
- Additional routes include /m/road-rush for learners and /p/:token for a generated parent link. Their full browser flows were not verified in this run. Keep parent links private.

## What the evidence supports

The merged API, real database constraints and live role reads were tested. The trial test supplied the scheduled time to the completion service. Visual navigation, responsive layouts and physical mobile operation still require rehearsal. Licensing, test outcomes, notifications, fleet replacement, full owner reports and compensation are incomplete. Supabase returned 503. Use the isolated preview. Do not run reset_demo.py.

Check VITE_API_BASE_URL and restart Vite. If login stops working after an API restart, sign out and sign in again. For missing records check the selected date, role, enrollment and API port before changing data.
