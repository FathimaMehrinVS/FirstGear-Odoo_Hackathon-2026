# Integration boundaries

M2 provides app.core.db.Base, get_db, app.core.deps.require_roles and auto-discovery of app/modules/*/router.py under /v1. M1 provides learners.user_id. M3 owns Alembic and app.models. Import the M2 models before generating migrations and review the SQL before applying it. No shared DDL is executed by this module.

Set DATABASE_URL locally at the repository root and JWT_SECRET (at least 32 characters) in backend/.env. Backend values override root values. Process variables win over both. Never share signing secrets or paste URLs into issues.
## Instructor roster
M3 should import instructors.models. instructors.user_id is unique and instructor_absences links multiple time intervals to one profile. Absence processing is pending.
## Booking and availability
M3 must enable btree_gist and migrate lessons with ex_instructor_overlap, ex_vehicle_overlap and ex_learner_overlap on half-open intervals. Reads vehicles directly pending fleet service. M1 provides enrollments, courses, learners and billing.service.add_lesson_charge(db, enrollment_row, lesson) without committing. Missing module returns 503 for paid bookings. Trial bookings without enrollment are pending.
## Lesson changes
M1 billing.service.void_lesson_charge(db, enrollment_row, lesson) is needed for early paid cancellations. Lists limit learners and instructors to their own lessons.
## Progress
M3 should migrate skills and lesson_skill_ratings with a unique lesson and skill pair. Requires a populated skill catalog. Only enrolled lessons supported.
## Absences
M3 can call scheduling.service.most_used_vehicle_id(db, enrollment_id) and get_lesson_stats(db, start, end) for completed hours. Vehicle-free lessons need manual attention.
## Browser session
M1 should mount AuthProvider inside QueryClientProvider with BrowserRouter and set VITE_API_BASE_URL ending in /v1. useAuth exposes api, user, login and logout.
## Training screens
M1 imports routes, nav and Training.tsx exports LessonsTab and ProgressTab. Enrollment number is manual pending M1 selection UI. M3 needs to migrate before live use.
## Training help
No new tables. Financial and licence questions, free-time search and Ollama are deferred. The widget relies on the existing auth provider.
