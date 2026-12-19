# FirstGear — Member 3 checklist: Fleet, Compliance & Insights

**You own:** vehicles, papers, breakdowns, fines, the licence pipeline and test booking, notifications and daily checks, the owner dashboard, and the **data platform & delivery** (repo, migrations, seed runner, test fixtures, README, deployment).
**Backend modules:** `fleet`, `licensing`, `notifications`, `reports` (+ `alembic/`, `app/models.py`, `scripts/seed.py`, `tests/conftest.py`)
**Tables:** `vehicles`, `vehicle_events`, `traffic_fines`, `licence_applications`, `licence_test_attempts`, `notifications`, `audit_logs` — plus migration authorship for all tables
**Branch:** `feature/m3-fleet-compliance` · you also merge `develop` → `main` · **Commit scope examples:** `feat(fleet): …`, `feat(licensing): …`, `chore(db): …`
**Effort:** ~11.25 h core + 1.25 h add-on (~32%)

---

## 0:00–1:00 — Design hour (all three)
- [ ] Architecture walkthrough: you walk the DDL and ER diagram
- [ ] Agree the DDL, API tables, error body and cross-module signatures; start `docs/api-contract.md`
- [ ] 0:40 — create the FirstGear GitHub repo, add collaborators, push root files (`README.md`, `.gitignore`, `.env.example`), create `develop` and the three branches
- [ ] Create `feature/m3-fleet-compliance`

## By 2:00 — Data platform + stubs
- [ ] `alembic.ini`, `alembic/env.py` (uses `settings.sqlalchemy_url`, `target_metadata = Base.metadata`)
- [ ] `app/models.py` auto-imports every `app/modules/*/models.py` (pkgutil)
- [ ] `tests/conftest.py`: test DB, per-test transaction rollback, `client`, `auth_headers(role)`, `make_learner`, `make_enrollment`, `make_vehicle`, `make_instructor`
- [ ] `scripts/seed.py` runner: masters M2 → M1 → M3, then histories M2 → M3 → M1; `scripts/reset_demo.py` (refuses unless `APP_ENV=local`)
- [ ] `.env.example` with every variable
- [ ] Your 4 `models.py` files from the DDL
- [ ] Stubbed `service.py` (with `# STUB`):
  - [ ] `fleet.find_free_vehicles` → all active of that type
  - [ ] `licensing.create_application` → creates the row
  - [ ] `licensing.get_licence_summary` → `None`
  - [ ] `notifications.notify` → logs only
- [ ] Empty `modules/compliance/routes.tsx` and `nav.ts` exported
- [ ] Chase M1 and M2 for their `models.py` at 2:00 sharp

## By 2:45 — CP-1 (hard dependency for real-data work; Review 1 ready)
- [ ] `0001_initial`: autogenerate from all models, then hand-add:
  - [ ] `CREATE EXTENSION IF NOT EXISTS btree_gist`
  - [ ] M2's three EXCLUDE constraints on `lessons`
  - [ ] `dl_eligible_from` generated column (`ll_issued_on + 30`)
  - [ ] `invoice_no_seq`
- [ ] `seed_compliance.py` + `seed_data/vehicles.json` (12 cars, 6 scooters)
- [ ] Fresh clone → `alembic upgrade head` → `python -m scripts.seed` → login works **on all three laptops**

## By 5:00 — CP-2: fleet is real
- [ ] Fleet CRUD + due flags (red ≤ 7 days, amber ≤ 14 days)
- [ ] `find_free_vehicles` real — tell M2
- [ ] `report_breakdown`: vehicle → `breakdown` + event; savepoint per lesson; move to a free same-type car or flag `needs_attention`; notify learner, instructor, owner
- [ ] `trace_fine`: lesson whose `[starts_at, ends_at)` contains the offence → instructor + learner, else `unassigned`
- [ ] Fleet tests green
- [ ] Fleet page on the real API
- [ ] **Demo:** vehicle list + fine trace on real data
- [ ] Module handoff (5 min)

## By 7:00 — Licensing
- [ ] `create_application` real (called by M1 on Car + Licence convert)
- [ ] `record_ll_issued` (`ll_expires_on = issued + relativedelta(months=6)`)
- [ ] Radar list (`expiring_within_days`), `advance_stage`
- [ ] `book_driving_test`: date ≥ `dl_eligible_from`, < `ll_expires_on`, `BALANCE_DUE` unless override, test car = M2's `most_used_vehicle_id`, lesson via M2's `book_lesson(lesson_type="test_day")`, sequential `attempt_no`
- [ ] `record_test_result`: fail → `dl_failed` + prompt; pass → `dl_passed`, enrollment completed, review request + next course offer
- [ ] Licence tests green
- [ ] Licence tracker page + export `<LicenceTab learnerId/>`

## By 8:30 — CP-3: full P0 story (Review 2 ready)
- [ ] `notify`, `list_my_notifications`, `mark_read` real
- [ ] `run_daily_checks` (tomorrow's reminders, LL expiring ≤ 30/7 days, vehicle papers ≤ 14 days) — idempotent via `dedupe_key`
- [ ] `GET /v1/alerts`
- [ ] Dashboard API: income from M1's `get_revenue_summary`, lessons from M2's `get_lesson_stats`, vehicle costs, first-attempt pass rate, enquiry conversion
- [ ] Dashboard page (KPI cards, income by source, income by course, cost per car, alerts)
- [ ] `<NotificationBell/>` (poll 30 s)
- [ ] Seed histories (3 weeks of lessons, invoices, fines) so the dashboard is full
- [ ] `grep "# STUB"` empty across the whole backend; full `pytest -q` green
- [ ] Merge `develop` → `main`

## 8:45 — Cross-review M1 (20 min)
- [ ] Run enquiry → convert → invoice → payment in UI and Swagger
- [ ] Check: convert is one transaction, GST rounding, idempotent payments, `require_roles`, error codes
- [ ] Post `REVIEW M1 by M3: 1) … 2) …`

## 9:00–9:45 — Render attempt (hard stop 9:45)
- [ ] Render Postgres (free) + `CREATE EXTENSION btree_gist`
- [ ] Web Service: root `backend`, build `pip install -r requirements.txt`, start `alembic upgrade head && python -m scripts.seed && uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health `/health`, env vars
- [ ] Static Site: root `frontend`, build `npm ci && npm run build`, publish `dist`, rewrite `/*` → `/index.html`, `VITE_API_BASE_URL`
- [ ] `CORS_ORIGINS` = static site URL; hosted smoke test
- [ ] Not green by 9:45 → drop it, localhost only

## By 10:30 — CP-4
- [ ] Breakdown result dialog polish
- [ ] Vehicle events/costs on dashboard
- [ ] Apply M2's review findings
- [ ] Merge `develop` → `main`
- [ ] **Reverse explanation:** explain M1's Front Office slice (convert transaction, GST rounding, idempotent payments, query invalidation)

## 10:45–12:15 — Add-ons
- [ ] A-3 WhatsApp click-to-send on reminders and dues (`https://wa.me/91…?text=…`)
- [ ] P2-1 readiness score in `GET /v1/readiness` (50% skills + 30% game accuracy + 20% course progress; ≥ 75 = Ready)
- [ ] 11:45 — E2E checklist run #1 (all 20 items)
- [ ] If behind: cut readiness score first

## 12:15–13:30 — Harden (CP-5 at 13:15, Review 3 ready)
- [ ] Run E2E items 15–20 + full cold start
- [ ] `python -m scripts.reset_demo` dry run
- [ ] `pg_dump -U firstgear -Fc firstgear -f demo.dump`
- [ ] 13:00 — E2E checklist run #2 all green
- [ ] Integration walkthrough at 12:45

## 13:30–15:00 — Freeze and present
- [ ] Feature freeze 13:30 — bug fixes only
- [ ] README final (setup, demo accounts, screenshots, hosted link if any)
- [ ] `docs/fleet-compliance.md`, `docs/demo-script.md`
- [ ] Merge `develop` → `main`, tag `v1.0-demo`, push
- [ ] Q&A drill
- [ ] Record video part 1 + upload; verify GitHub repo opens cleanly
- [ ] Two full rehearsals

---

## Your endpoints
- [ ] `GET/POST /v1/vehicles`, `PATCH /v1/vehicles/{id}`
- [ ] `POST /v1/vehicles/{id}/breakdown`, `GET/POST /v1/vehicles/{id}/events`
- [ ] `GET/POST /v1/traffic-fines`
- [ ] `GET /v1/licence-applications?stage=&expiring_within_days=&learner_id=`, `PATCH /v1/licence-applications/{id}`
- [ ] `POST /v1/licence-applications/{id}/learner-licence`, `POST /v1/licence-applications/{id}/driving-test`
- [ ] `POST /v1/licence-test-attempts/{id}/result`, `GET /v1/readiness`
- [ ] `GET /v1/alerts`, `GET /v1/notifications?unread=true`, `POST /v1/notifications/{id}/read`, `POST /v1/jobs/daily-checks`
- [ ] `GET /v1/dashboard?period=`, `GET /v1/reports/instructor-hours?month=`, `GET /v1/reports/dashboard.csv`

## Your pages and components
- [ ] `/fleet` (+ Fines tab) · [ ] `/licence` · [ ] `/` owner dashboard · [ ] `<LicenceTab/>` · [ ] `<NotificationBell/>`
- [ ] Query invalidation after breakdown: `["vehicles"]`, `["lessons"]`, `["alerts"]`, `["notifications"]`; after licence actions: `["licence-applications"]`, `["licence", learnerId]`, `["lessons"]`

## Your tests (`test_fleet.py`, `test_licensing.py`, `test_reports.py`)
- [ ] Breakdown with 3 lessons and 2 free cars → 2 moved, 1 `needs_attention`, notifications created, past lessons untouched
- [ ] Fine at 07:20 in a 07:00–07:45 lesson → that instructor; at 07:45 exactly → not that lesson; at 05:00 → `unassigned`
- [ ] `find_free_vehicles` excludes `breakdown` / `in_service` and overlapping lessons
- [ ] LL issued 2026-12-05 → eligible 2027-01-04, expires 2027-06-05
- [ ] Test on 2027-01-03 → `TEST_TOO_EARLY`; on/after expiry → `LL_EXPIRED`
- [ ] Balance due → `BALANCE_DUE`; with override → ok
- [ ] Second attempt after fail → `attempt_no` 2; test car = most used
- [ ] Daily checks run twice → second run creates 0
- [ ] Dashboard totals equal hand-computed seed values; pass rate counts only `attempt_no = 1`, excludes pending
- [ ] `alembic downgrade base && alembic upgrade head` works on a scratch DB

## E2E checklist items you run (15–20) — you also own the full list
- [ ] 15. Car 7 breakdown → moved + flagged + notifications
- [ ] 16. Fine → traced to instructor
- [ ] 17. LL issued → earliest test + expiry shown; early test rejected
- [ ] 18. Daily checks create reminders once (run twice)
- [ ] 19. Dashboard numbers match a manual SQL query
- [ ] 20. Restart all processes → data still there; Wi-Fi off → demo still works

## Migration requests from M1 / M2
- [ ] On "MIGRATION REQUEST": pull `develop`, `alembic revision --autogenerate -m "<desc>"`, review (autogenerate misses EXCLUDE and generated columns), `alembic upgrade head`, push within 15 min
- [ ] Multiple heads → `alembic merge heads -m "merge heads"`

## Never edit (ask the owner)
`backend/app/core/**`, `main.py`, `requirements.txt`, `frontend/src/shared/auth/**` (M2) · `frontend/package.json`, `App.tsx`, `src/shared/**` (M1) · other members' modules, `models.py` files and seed files (you generate migrations from their models but never edit them)

## Questions you must answer in reviews
- [ ] Why is the database normalised this way; why is a licence application its own table?
- [ ] How do FKs, CHECKs and EXCLUDE constraints keep integrity? One example each
- [ ] How are one-to-many and many-to-many relationships implemented in SQLAlchemy?
- [ ] How does the breakdown reassign stay consistent if one lesson can't move?
- [ ] How are licence dates computed; why is one a generated column and the other not?
- [ ] How do migrations work in a team of three without conflicts?
- [ ] How do you test the business workflow (fixtures, rollback, factories)?
- [ ] How is the dashboard calculated and verified?
- [ ] How is the app deployed; what if Render's free server sleeps or its free database expires?
- [ ] Explain M2's booking concurrency and M1's convert flow in your own words

## Definition of done
- [ ] Fresh clone → migrate → seed works on every laptop
- [ ] Car 7 breakdown moves lessons, flags the unmovable one, notifies, board updates
- [ ] Fine traced to the right instructor and learner
- [ ] Licence radar, early-test rejection, test-day car and pass/fail follow-ups work
- [ ] Daily checks idempotent; bell shows them
- [ ] Dashboard numbers verified against SQL; CSV export works
- [ ] Your endpoints match the contract; standard error body; `require_roles` everywhere
- [ ] Your tests and the full suite green; no `# STUB` anywhere
- [ ] README, `.env.example`, `docs/fleet-compliance.md`, `demo.dump` ready; `main` tagged `v1.0-demo`
- [ ] You can demo your slice alone in 90 seconds
- [ ] (Optional) Hosted link works or is consciously dropped
