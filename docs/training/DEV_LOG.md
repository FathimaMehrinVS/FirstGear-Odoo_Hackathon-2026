# Development journal

## 2026-12-19 • Runtime and authentication baseline
e7434c8 introduced app/core and app/main.py. 49a2855 added modules/auth and role guards. Passwords are verified with bcrypt. The token identifies a user, whose role is read again on every request so disabled accounts lose access. See API_REFERENCE for examples.

## 2026-12-19 • Environment discovery
backend/app/core/config.py now resolves both settings files relative to its own location. Pydantic previously missed root settings when launched inside backend. Added the five files in docs/training to capture setup, requests, integration and tests. No model changes. Five tests passed. DNS initially failed, then the pooler resolved and GET /health returned 200 using Psycopg. M3 still owns schema verification. Find this commit with git log -- docs/training/DEV_LOG.md.
## 2026-12-19 • Instructor roster
A user signs in once and has one instructor profile. The roster joins active accounts with profiles without returning pay. The shift helper converts both ends to school time and checks the whole lesson fits.

Changed backend/app/modules/instructors backend/tests/test_instructors.py and all five training notes. M3 should import instructors.models. instructors.user_id is unique and instructor_absences links multiple time intervals to one profile. Absence processing is pending. 7 passed including roster permissions and exact shift edges. No new failures. Previous config commit 0181f0a. See API_REFERENCE for examples. Git subject — feat(instructors): register qualified instructors and enforce shift windows
## 2026-12-19 • Booking and availability
The grid loads resources once per day. Booking locks the enrollment and instructor, checks live conflicts again and flushes before billing. Equal end and start times are safe. A repeated key with the same actor and slot returns the original lesson.

```mermaid
flowchart LR
 A[Enrollment lock] --> B{Replay?}
 B -->|Yes| C[Existing lesson]
 B -->|No| D[Check availability]
 D --> E[Insert lesson]
 E --> F[Charge if extra]
 F --> G[Commit together]
```

Changed backend/app/modules/scheduling backend/tests/test_scheduling.py and all five training notes. M3 must enable btree_gist and migrate lessons with ex_instructor_overlap, ex_vehicle_overlap and ex_learner_overlap on half-open intervals. Reads vehicles directly pending fleet service. M1 provides enrollments, courses, learners and billing.service.add_lesson_charge(db, enrollment_row, lesson) without committing. Missing module returns 503 for paid bookings. Trial bookings without enrollment are pending. 14 passed. SQLite verifies clashes, replay, shift limits and adjacent lessons. Billing mocked. PostgreSQL DDL compiled only. Previous roster commit f054150. See API_REFERENCE for examples. Git subject — feat(scheduling): validate availability and reserve lessons with replay protection
## 2026-12-19 • Lesson changes
Balances count scheduled and consumed course rows so cancellation cannot leave a counter out of sync. Under three hours counts as consumed. Exactly three hours restores credit. Moves require the displayed version and recheck availability ignoring the original slot. To prevent bypassing late cancellation, moves inside three hours are blocked pending team confirmation.

Changed backend/app/modules/scheduling backend/tests/test_scheduling.py and all five training notes. M1 billing.service.void_lesson_charge(db, enrollment_row, lesson) is needed for early paid cancellations. Lists limit learners and instructors to their own lessons. 18 passed including 179, 180 and 181 minutes, released slots, stale versions and learner privacy. No live billing. Booking commit 2747f29. See API_REFERENCE for examples. Git subject — feat(scheduling): track lesson balances and handle cancellations and moves
## 2026-12-19 • Progress
The assigned instructor closes a started lesson once. Each rating links one lesson and one skill. Sorting by lesson time lets the API return the latest rating and its difference from the previous one.

Changed backend/app/modules/scheduling backend/tests/test_scheduling.py and all five training notes. M3 should migrate skills and lesson_skill_ratings with a unique lesson and skill pair. Requires a populated skill catalog. Only enrolled lessons supported. 19 passed including invalid score, wrong instructor, learner isolation and rating trend. No live migrations. Previous milestone 68132fd. See API_REFERENCE for examples. Git subject — feat(training): record instructor outcomes and learner skill trends
## 2026-12-19 • Absences
An absence blocks overlapping lessons. Candidate instructors are ranked by preference, checked again under a lock and assigned in the same transaction. Lessons without a substitute stay visible with needs_attention set.

Changed backend/app/modules/scheduling backend/tests/test_scheduling.py and all five training notes. M3 can call scheduling.service.most_used_vehicle_id(db, enrollment_id) and get_lesson_stats(db, start, end) for completed hours. Vehicle-free lessons need manual attention. 20 passed. Absence tests cover adjacent lessons, substitute assignment, exhausted capacity and availability. Reporting helpers pending live verification. Previous milestone 63010a4. See API_REFERENCE for examples. Git subject — feat(instructors): reassign lessons during absences and flag unresolved slots
## 2026-12-19 • Browser session
The token stays in React memory. A refresh signs out. On login the provider fetches the current user before redirecting and clears cached records across accounts. Backend role guards remain authoritative.

Changed frontend/src/shared/auth and all five training notes. M1 should mount AuthProvider inside QueryClientProvider with BrowserRouter and set VITE_API_BASE_URL ending in /v1. useAuth exposes api, user, login and logout. Strict TypeScript passed in a temporary React 19 project with React Router 7, Query 5, Vite 6 and TypeScript 5. No mounted app yet. Absence commit 07db1b8. See API_REFERENCE for examples. Git subject — feat(auth): connect React login and role guards to FirstGear
## 2026-12-19 • Training screens
The board offers available times and valid resource choices for an enrollment number. Mobile views show personal lessons, the next booking, cancellation warnings and instructor feedback. Query invalidation reloads records after a change.

Changed frontend/src/modules/training and all five training notes. M1 imports routes, nav and Training.tsx exports LessonsTab and ProgressTab. Enrollment number is manual pending M1 selection UI. M3 needs to migrate before live use. Strict TypeScript passed for all M2 screens. Supabase SELECT 1 and health 200 repeated. None of users, instructors, lessons, learners, vehicles or enrollments visible in public schema. No browser E2E. Auth commit 9f46a3e. See API_REFERENCE for examples. Git subject — feat(training): connect schedule and mobile dashboards to lesson APIs
## 2026-12-19 • Training help
AssistantWidget displays suggested questions and a source label. The API matches keywords and looks up the signed-in learner rather than accepting IDs in the question. The service needs a database for personal answers, but no language model.

Changed backend/app/modules/assistant backend/tests/test_scheduling.py frontend/src/modules/training/AssistantWidget.tsx frontend/src/modules/training/Training.tsx and all five training notes. No new tables. Financial and licence questions, free-time search and Ollama are deferred. The widget relies on the existing auth provider. 21 backend tests passed including a second learner requesting the first learner's information and the 500-character limit. Strict TypeScript passed. Screens commit cf1d1b8. See API_REFERENCE for examples. Git subject — feat(assistant): answer role-scoped training questions without an AI service
## 2026-12-19 • Mobile booking keys
Training.tsx previously called randomUUID during render, which can fail on phone browsers over local HTTP. The booking form now generates a 16-byte random key with getRandomValues. TypeScript passed and 1,000 test keys were distinct without randomUUID. Real phone testing is pending.
