# FirstGear — Member 1 checklist: Front Office & Revenue

**You own:** enquiry → trial → enrollment → invoice → payment → dues, learner records, parent link, the Road Rush game, and the **frontend platform** everyone builds on.
**Backend modules:** `learners`, `crm`, `enrollment`, `billing`, `game`
**Tables:** `learners`, `enquiries`, `courses`, `enrollments`, `invoices`, `invoice_items`, `payments`, `learner_documents`, `practice_questions`, `game_sessions`, `game_answers` (+ `invoice_no_seq`)
**Branch:** `feature/m1-front-office` · **Commit scope examples:** `feat(crm): …`, `feat(billing): …`, `feat(shared): …`
**Effort:** ~11 h core + 2.5 h add-on (~35%)

---

## 0:00–1:00 — Design hour (all three)
- [ ] Architecture walkthrough: you walk the pages and the frontend module exports (`routes.tsx`, `nav.ts`, shared components)
- [ ] Agree the DDL, API tables, error body `{status, code, message, timestamp}` and cross-module signatures
- [ ] Draft `frontend/src/shared/types/common.ts` (`Role`, `AppRoute`, `NavItem`, `Page<T>`, `ApiError`)
- [ ] Clone repo, create `feature/m1-front-office` from `develop`, push

## By 2:00 — Frontend platform (hard dependency for M2 and M3)
- [ ] Vite + React + TS, Tailwind, shadcn/ui init, path alias `@/`
- [ ] shadcn components: `button card dialog input select table tabs badge toast sheet skeleton dropdown-menu`
- [ ] `shared/layouts/staff-layout.tsx` (sidebar built from the three `nav.ts` arrays, bell slot) and `mobile-layout.tsx` (bottom tabs)
- [ ] `shared/api/api-client.ts` (axios, `VITE_API_BASE_URL`, Bearer token from `useAuth`, 401 → logout, `withMocks()` behind `VITE_USE_MOCKS`)
- [ ] `shared/api/use-api-error.ts` (error → toast with `message`)
- [ ] Shared components: `DataTable`, `FormDialog`, `StatusBadge` (all enum colours), `Money`, `PageHeader`, `EmptyState`, `ErrorCard`
- [ ] `shared/lib/format.ts` (`formatMoney` en-IN, `formatDateTime` Asia/Kolkata)
- [ ] `App.tsx` mounting `frontOfficeRoutes`, `trainingRoutes`, `complianceRoutes` inside the right layout + `RequireRole` (from M2)
- [ ] Empty `modules/front-office/routes.tsx` and `nav.ts` exported
- [ ] Your 5 backend `models.py` files written from the DDL
- [ ] Stubbed `service.py` for every function others call (with `# STUB`):
  - [ ] `learners.get_learner` (real — simple get)
  - [ ] `enrollment.get_enrollment(lock=False)` (real — simple get)
  - [ ] `enrollment.get_lesson_balance` → `LessonBalance(20, 0, 0, 20)`
  - [ ] `billing.add_lesson_charge` → `None`
  - [ ] `billing.void_lesson_charge` → no-op
  - [ ] `billing.get_balance_due` → `Decimal("0")`
  - [ ] `billing.get_revenue_summary` → zeros
- [ ] Merge to `develop`, tell the team "shell is in"

## By 2:45 — CP-1
- [ ] `learners` + `crm` schemas, services, routers (CRUD, list, search)
- [ ] Enquiries page on mocks (`mocks/enquiries.json`, `learners.json`, `courses.json`)
- [ ] On your laptop: `alembic upgrade head` + `python -m scripts.seed` + login works

## By 5:00 — CP-2: one real flow end to end
- [ ] `book_trial` (creates prospect learner, calls M2's `scheduling.book_lesson`)
- [ ] `convert_enquiry` in one transaction: enrollment (price + lesson count snapshot) + learner `active` + invoice + `licensing.create_application` (M3) for Car + Licence
- [ ] `enroll` with age check (`min_age` 18 → `UNDER_AGE`) and one-active-enrollment rule
- [ ] `get_lesson_balance` real (queries M2's `lessons`, read-only)
- [ ] Learners list (debounced search) + Learner detail shell on real API
- [ ] **Demo:** enquiry → trial → convert works in the UI on real data
- [ ] Module handoff (5 min): show one endpoint in Swagger, one page, one table

## By 7:00 — Billing
- [ ] `billing/gst.py` `price_line()` with `Decimal` + `ROUND_HALF_UP`, SGST = GST − CGST
- [ ] `create_course_invoice` on convert; invoice no `FG/2026-27/000123` from `invoice_no_seq`
- [ ] Govt fee lines at 0% GST, shown separately
- [ ] `record_payment` (idempotency key, `OVERPAYMENT` check, status unpaid → partially_paid → paid)
- [ ] `add_lesson_charge` (₹450 + GST extra / ₹700 refresher) and `void_lesson_charge` real — tell M2
- [ ] `get_dues`, `get_balance_due` real
- [ ] Billing list, Dues tab, invoice view, Record Payment dialog
- [ ] Query invalidation after payment: `["invoices"]`, `["invoice", id]`, `["dues"]`, `["learner", learnerId]`

## By 8:30 — CP-3: full P0 story (Review 2 ready)
- [ ] Learner detail composes `<LessonsTab/>`, `<ProgressTab/>` (M2) and `<LicenceTab/>` (M3)
- [ ] Learner detail own tabs: Overview, Billing, Timeline (`GET /learners/{id}/history`)
- [ ] `get_revenue_summary` real (used by M3's dashboard)
- [ ] Parent view `/p/:token` + `GET /v1/parent/{token}` (token = `secrets.token_urlsafe(32)`)
- [ ] `grep "# STUB"` returns nothing in your modules
- [ ] Your tests green

## 8:45 — Cross-review M2 (20 min)
- [ ] Run M2's booking flow in UI and Swagger; try one invalid input and one clash
- [ ] Check: thin routers, `require_roles` everywhere, error codes from the shared list, no `# STUB`
- [ ] Post `REVIEW M2 by M1: 1) … 2) …` with must-fix / nice

## By 10:30 — CP-4
- [ ] Apply M3's review findings on your code
- [ ] Empty / error / loading states on all your pages
- [ ] Invoice print view fits one A4 page
- [ ] **Reverse explanation:** explain M2's Training slice (booking concurrency, 3-hour rule, countdown) without help

## 10:45–12:15 — A-1 Road Rush India (add-on)
- [ ] Road Rush `POST /v1/game/sessions` starts a car or two-wheeler run without requiring quiz questions
- [ ] `POST /v1/game/sessions/{id}/checkpoints`: speed at or below 30 km/h = +50; stop at or below 1.5 km/h = +100; missed checkpoint = −25 and one life; score ≥ 0; speed checkpoint before STOP; both checkpoints before finish; each checkpoint once per run
- [ ] `POST /v1/game/sessions/{id}/finish`
- [ ] Game UI level 1 for car and two-wheeler (vehicle pick, question card, score, explanation)
- [ ] If time: animated road + SVG sign components, levels 2–3, leaderboard, mistakes deck
- [ ] If behind: ship level 1 only

## 12:15–13:30 — Harden (CP-5 at 13:15, Review 3 ready)
- [ ] Run E2E checklist items 1–7 (see below)
- [ ] Fix bugs; phone check of parent view and game
- [ ] Integration walkthrough at 12:45 (all three trace the demo story through the code)

## 13:30–15:00 — Freeze and present
- [ ] Feature freeze 13:30 — bug fixes only
- [ ] `docs/front-office.md` (purpose, endpoints, rules, screenshots)
- [ ] Screenshots for README (send to M3)
- [ ] Q&A drill (5 random shared questions)
- [ ] Record video part 3 + closing line
- [ ] Two full rehearsals

---

## Your endpoints
- [ ] `GET/POST /v1/enquiries`, `PATCH /v1/enquiries/{id}`
- [ ] `POST /v1/enquiries/{id}/trial`, `POST /v1/enquiries/{id}/convert`
- [ ] `GET /v1/learners?search=&status=`, `GET/PATCH /v1/learners/{id}`, `GET /v1/learners/{id}/history`
- [ ] `GET /v1/courses`, `POST /v1/enrollments`, `GET /v1/enrollments/{id}/balance`, `POST /v1/enrollments/{id}/sign`
- [ ] `GET /v1/invoices`, `GET /v1/invoices/{id}`, `POST /v1/invoices`, `POST /v1/invoices/{id}/payments`, `GET /v1/dues`
- [ ] `GET /v1/parent/{token}`
- [ ] (P1, if time) `POST /v1/learners/{id}/documents`
- [ ] (Add-on) `/v1/game/*`

## Your pages
- [ ] `/enquiries` · [ ] `/learners` · [ ] `/learners/:id` (shell + Overview, Billing, Timeline) · [ ] `/billing` · [ ] `/billing/invoices/:id` · [ ] `/p/:token` · [ ] `/m/road-rush`

## Your tests (`test_crm.py`, `test_billing.py`, `test_game.py`)
- [ ] `price_line(10500, 1, 18)` → 10500.00 / CGST 945.00 / SGST 945.00 / total 12390.00
- [ ] Odd-paise case: CGST + SGST equals GST exactly
- [ ] Payments 6195 + 7195 on 13390 → `paid`; third payment → `OVERPAYMENT`
- [ ] Same `Idempotency-Key` twice → one payment row
- [ ] `add_lesson_charge` adds 450 + GST; `void_lesson_charge` removes it and recomputes totals
- [ ] Convert reuses the trial learner; converting a `lost` enquiry → `INVALID_TRANSITION`
- [ ] Car course for a 17-year-old → `UNDER_AGE`
- [ ] Duplicate phone → `DUPLICATE_LEARNER` with existing id
- [ ] Learner reading another learner's invoice → 404
- [ ] Game: speed/stop thresholds, safe and missed checkpoint scoring, duplicate checkpoint → 409, finish and saved run summary

## E2E checklist items you run (1–7)
- [ ] 1. Cold start with `start-demo.ps1` < 1 min
- [ ] 2. Login as each role; wrong password message
- [ ] 3. Enquiry → trial → convert; no duplicate learner
- [ ] 4. Invoice shows CGST, SGST, govt fee apart
- [ ] 5. Two payments → paid; double-click → one payment
- [ ] 6. Dues list correct
- [ ] 7. Parent link shows progress + dues without login

## Never edit (ask the owner)
`backend/app/core/**`, `main.py`, `requirements.txt`, `frontend/src/shared/auth/**` (M2) · `alembic/**`, `app/models.py`, `tests/conftest.py`, `scripts/seed.py`, README, `.env.example` (M3) · `modules/training/**`, `modules/compliance/**` and their backend modules

## Questions you must answer in reviews
- [ ] Why two layouts and module folders?
- [ ] How does the frontend handle a 409 from booking?
- [ ] How does state management work (TanStack Query vs context)?
- [ ] How does a page talk to the backend (api-client, token, base URL, mocks)?
- [ ] Walk through Convert — what if the invoice insert fails?
- [ ] How is GST calculated; why are govt fees separate?
- [ ] Why is enrollment separate from learner?
- [ ] How do you prevent duplicate payments?
- [ ] How does the game prevent score tampering?
- [ ] Explain M2's 3-hour rule and M3's breakdown reassign in your own words

## Definition of done
- [ ] Enquiry → trial → convert → invoice → two payments → dues works in the UI on seeded data
- [ ] All your endpoints match the contract and appear in Swagger with descriptions
- [ ] Data persists across a backend restart
- [ ] Validation errors show field messages; business errors show a toast; no blank screens
- [ ] Every route has `require_roles`; learner-scoped queries filter by caller
- [ ] Your tests green; no `# STUB` in your modules
- [ ] Learner detail shows all tabs with real data
- [ ] M2 and M3 use the shell, shared components and `api-client` without editing your files
- [ ] `docs/front-office.md` written
- [ ] You can demo your slice alone in 90 seconds
- [ ] (Add-on) Road Rush level 1 playable for car and two-wheeler
