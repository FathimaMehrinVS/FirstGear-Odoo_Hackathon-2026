# DriveDesk — Member 2 checklist: Training Operations

**You own:** instructors, shifts, absences, availability, conflict-free booking, cancel and countdown, lesson progress, instructor and learner mobile screens, the AI assistant, and the **backend runtime + auth** everyone depends on.
**Backend modules:** `core`, `auth`, `instructors`, `scheduling`, `assistant` (+ `main.py`, `requirements.txt`)
**Tables:** `users`, `instructors`, `instructor_absences`, `lessons`, `skills`, `lesson_skill_ratings`
**Branch:** `feature/m2-training` · **Commit scope examples:** `feat(scheduling): …`, `feat(core): …`, `feat(auth): …`
**Effort:** ~11.5 h core + 1.5 h add-on (~33%)

---

## 0:00–1:00 — Design hour (all three)
- [ ] Architecture walkthrough: you present the architecture (SPA → modular monolith → PostgreSQL, why one transaction per workflow)
- [ ] Agree the DDL, API tables, error body and cross-module signatures
- [ ] Draft `core/errors.py` and the auth flow
- [ ] Clone repo, create `feature/m2-training` from `develop`, push

## By 1:45 — Backend runtime (hard dependency for M1 and M3)
- [ ] `core/config.py` (pydantic-settings; `sqlalchemy_url` rewrites `postgresql://` → `postgresql+psycopg://`)
- [ ] `core/db.py` (engine, `SessionLocal`, `Base`, `get_db` that rolls back on exception)
- [ ] `core/security.py` (bcrypt hash/verify, JWT encode/decode, 8 h)
- [ ] `core/deps.py` (`get_current_user`, `require_roles(*roles)`)
- [ ] `core/errors.py` (`AppError`, `NotFound`, `Conflict`, `RuleViolation`, `require()`, handlers, Pydantic 422 → standard body, `IntegrityError` constraint-name → code map)
- [ ] `core/logging.py` (JSON logs, request id, no PII)
- [ ] `core/common.py` (`Page[T]`, timestamp mixin)
- [ ] `main.py`: app factory, CORS from `CORS_ORIGINS`, handlers, `/health` with DB ping, router auto-discovery loop
- [ ] `requirements.txt`
- [ ] Merge to `develop`, tell the team "core is in"

## By 2:00 — Stubs and models
- [ ] `auth` module: `POST /v1/auth/login`, `GET /v1/auth/me` (role + `learner_id` / `instructor_id`)
- [ ] Your 4 `models.py` files from the DDL
- [ ] Stubbed `service.py` (with `# STUB`):
  - [ ] `scheduling.book_lesson(db, actor, req, idempotency_key, lesson_type=None)` → creates the row without rules
  - [ ] `instructors.find_free_instructors` → all active
  - [ ] `scheduling.get_lesson_stats` → zeros
  - [ ] `scheduling.most_used_vehicle_id` → `None`
- [ ] Send the three EXCLUDE constraints to M3 for `0001_initial`
- [ ] Empty `modules/training/routes.tsx` and `nav.ts` exported

## By 2:45 — CP-1
- [ ] `instructors` service + `find_free_instructors` (vehicle type, shift, not absent, no overlap, female-preference ranking)
- [ ] Frontend `shared/auth/`: `auth-context.tsx` (`useAuth`), `login-page.tsx`, `require-role.tsx`
- [ ] Schedule board skeleton on mocks
- [ ] **Login works on the real API**

## By 5:00 — CP-2: booking is real
- [ ] `get_availability` (15-min grid 06:00–20:00 × free instructors × M3's `find_free_vehicles`)
- [ ] `book_lesson` with all rules: hours, shift, absence, vehicle type, vehicle `active`, lock enrollment row, extra-lesson detection, idempotency key, `IntegrityError` → `INSTRUCTOR_BUSY` / `VEHICLE_BUSY` / `LEARNER_BUSY`
- [ ] `cancel_lesson` (< 3 h → `late_cancelled`, counted; else `cancelled`; early-cancelled extra → M1's `void_lesson_charge`)
- [ ] Overlap and 3-hour tests green
- [ ] **Demo:** book from Swagger, clash → 409
- [ ] Tell M1 and M3 "`book_lesson` is real"
- [ ] Module handoff (5 min)

## By 7:00 — Progress
- [ ] `complete_lesson` + skill ratings (1–5) + remarks (only that lesson's instructor)
- [ ] `mark_no_show`
- [ ] `reschedule_lesson` with `version` → `STALE_VERSION`
- [ ] `get_progress` (latest rating per skill + trend + remarks)
- [ ] Book dialog on the real API
- [ ] Export `<LessonsTab learnerId/>` and `<ProgressTab learnerId/>`
- [ ] Switch to M1's real `add_lesson_charge` and M3's real `find_free_vehicles`

## By 8:30 — CP-3: full P0 story (Review 2 ready)
- [ ] Instructor My Day `/m/today` + Complete sheet (big tap targets)
- [ ] `add_absence` + `reassign_instructor_lessons` (respect woman-instructor preference; unmovable → `needs_attention`)
- [ ] `get_lesson_stats`, `most_used_vehicle_id` real
- [ ] `grep "# STUB"` returns nothing in your modules
- [ ] Your tests green

## 8:45 — Cross-review M3 (20 min)
- [ ] Run Car 7 breakdown, fine trace, licence test booking
- [ ] Check: savepoints, transactions, `require_roles`, error codes, migrations correct
- [ ] Post `REVIEW M3 by M2: 1) … 2) …`

## By 10:30 — CP-4
- [ ] Learner home `/m/home`: next lesson, lessons-left ring, self-book / move / cancel with "will count" warning under 3 h
- [ ] Apply M1's review findings
- [ ] Mobile polish on a real phone
- [ ] **Reverse explanation:** explain M3's Fleet & Compliance slice (breakdown savepoints, licence dates, migrations)

## 10:45–12:15 — A-2 DriveDesk Assistant (add-on)
- [ ] Intent router (keywords + difflib) + data intents: lessons left, next lesson, dues, test dates, course info, weakest skills
- [ ] Staff intents: who is free at a time, needs-attention lessons
- [ ] `faq.json` matcher
- [ ] `POST /v1/assistant/chat` → `{answer, source, actions, suggestions}`; `GET /v1/assistant/status`
- [ ] Context = caller's own rows only; 500-char input cap; no message text logged
- [ ] `<AssistantWidget/>` with source badge and action buttons
- [ ] If time: Ollama path behind `AI_ENABLED`, 20 s timeout, "AI offline" badge
- [ ] If behind: ship rule-based only

## 12:15–13:30 — Harden (CP-5 at 13:15, Review 3 ready)
- [ ] Run E2E checklist items 8–14 (see below)
- [ ] RBAC negative tests
- [ ] Bug fixes
- [ ] Integration walkthrough at 12:45

## 13:30–15:00 — Freeze and present
- [ ] Feature freeze 13:30 — bug fixes only
- [ ] `docs/training.md` and `docs/architecture.md` (final diagram + reasons)
- [ ] Swagger descriptions on your routes
- [ ] Q&A drill
- [ ] Record video part 2 (architecture + scheduling)
- [ ] Two full rehearsals

---

## Your endpoints
- [ ] `POST /v1/auth/login`, `GET /v1/auth/me`
- [ ] `GET /v1/instructors`, `POST /v1/instructors/{id}/absences`, `GET /v1/instructors/me/today`
- [ ] `GET /v1/availability?enrollment_id=&date=`
- [ ] `GET /v1/lessons?date=&instructor_id=&vehicle_id=&learner_id=`, `POST /v1/lessons`
- [ ] `PATCH /v1/lessons/{id}/reschedule`, `POST /v1/lessons/{id}/cancel`, `/complete`, `/no-show`
- [ ] `GET /v1/skills?vehicle_type=`, `GET /v1/learners/{id}/progress` (declared in the scheduling router)
- [ ] `GET /health`
- [ ] (Add-on) `POST /v1/assistant/chat`, `GET /v1/assistant/status`

## Your pages and components
- [ ] `/login` · [ ] `/schedule` (board + Book dialog) · [ ] `/m/today` · [ ] `/m/home` · [ ] `<LessonsTab/>` · [ ] `<ProgressTab/>` · [ ] `<AssistantWidget/>`
- [ ] Query invalidation after book/move/cancel: `["lessons"]`, `["availability"]`, `["balance", enrollmentId]`, `["learner", learnerId]`; after complete: `["my-day"]`, `["progress", learnerId]`

## Your tests (`test_scheduling.py`, `test_auth.py`, `test_assistant.py`)
- [ ] Same car 07:00–07:45 vs 07:30–08:15 → `VEHICLE_BUSY`
- [ ] Back-to-back 07:00–07:45 and 07:45–08:30 → both succeed
- [ ] Same instructor overlap → `INSTRUCTOR_BUSY`; same learner → `LEARNER_BUSY`
- [ ] Cancel at 2h59m → counted; at 3h01m → not counted; late-cancelled slot rebookable
- [ ] 20 consumed/booked → next booking is `extra` and M1's charge is called
- [ ] 05:45 → `OUTSIDE_HOURS`; evening instructor at 07:00 → `OUTSIDE_SHIFT`; scooter in car course → `VEHICLE_TYPE_MISMATCH`; broken car → `VEHICLE_UNAVAILABLE`
- [ ] Same `Idempotency-Key` twice → one lesson; old `version` → `STALE_VERSION`
- [ ] Wrong password 401; instructor on `/v1/invoices` 403; learner reading another learner's lessons → 404/empty
- [ ] Absence reassigns to a free instructor, woman instructor if preferred
- [ ] (Add-on) "how many lessons left" answers from DB with AI off; learner A's context never holds learner B's data

## E2E checklist items you run (8–14)
- [ ] 8. Book a lesson; clash shows 409 toast
- [ ] 9. Late cancel shows "counted"; countdown matches
- [ ] 10. 21st lesson becomes chargeable extra
- [ ] 11. Instructor completes lesson with ratings; Progress tab updates
- [ ] 12. Learner self-books on phone
- [ ] 13. Instructor marked sick → lessons move
- [ ] 14. Learner cannot open another learner's URL (404)

## Never edit (ask the owner)
`frontend/package.json`, `App.tsx`, `src/shared/**` except `shared/auth/` (M1) · `alembic/**`, `app/models.py`, `tests/conftest.py`, `scripts/seed.py`, README, `.env.example` (M3) · `modules/front-office/**`, `modules/compliance/**` and their backend modules

## Questions you must answer in reviews
- [ ] How does FastAPI process a request, step by step?
- [ ] Where is business logic and why not in routers?
- [ ] How are transactions handled in `book_lesson`; what is locked and why?
- [ ] Two staff book Car 7 at 07:00 at the same second — what happens?
- [ ] How is data validated at each layer?
- [ ] How is the 3-hour rule implemented and its boundary tested?
- [ ] How does the countdown stay correct without a stored counter?
- [ ] How do role guards work on frontend and backend; which is the real security?
- [ ] How does the assistant avoid inventing facts or leaking data?
- [ ] Explain M1's GST calculation and M3's licence radar in your own words

## Definition of done
- [ ] Login works for all four roles; `/auth/me` drives the redirect
- [ ] Booking from the board and the learner phone; clash shows a clear 409 toast
- [ ] Countdown, late-cancel and extra-lesson rules work and are tested
- [ ] Instructor completes a lesson on a phone; Progress tab shows it for every instructor
- [ ] Instructor absence moves lessons; unmovable ones flagged
- [ ] M1 and M3 use `core/` without editing it; every route uses `require_roles`
- [ ] Standard error body everywhere; no stack traces; logs have request ids and no PII
- [ ] Your tests green; no `# STUB` in your modules
- [ ] `docs/training.md` + `docs/architecture.md` written
- [ ] You can demo your slice alone in 90 seconds
- [ ] (Add-on) Assistant answers data questions offline; AI path optional
