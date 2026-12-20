# Integration sequence and rehearsal

> **Current state (2026-12-19):** The backend supports optional enquiry email and confirmed identity on conversion, then Staff invitation and learner activation. The nullable email migration `0010_enquiry_email` is local and unapplied. Backend suite: 126 passed, one deprecation warning; frontend TypeScript passed. PostgreSQL concurrency tests, shared migration application and M3 conversion/invitation/activation UI remain pending. Current API examples and results are in [API_CONTRACTS.md](API_CONTRACTS.md), [CONVERSION_WORKFLOW.md](CONVERSION_WORKFLOW.md), [ROLE_PERMISSIONS.md](ROLE_PERMISSIONS.md) and [TEST_RESULTS.md](TEST_RESULTS.md). The rehearsal matrix below is future acceptance guidance, not a claim that browser flows passed.

The schedule and effort estimates below are the original joint rehearsal plan. Current implementation findings and test results are in [TEST_RESULTS](TEST_RESULTS.md), role rules in [ROLE_PERMISSIONS](ROLE_PERMISSIONS.md), and the implemented conversion contract in [CONVERSION_WORKFLOW](CONVERSION_WORKFLOW.md). The browser matrix is still prospective; do not present its unrun browser steps as passing.

## Execution budget

Estimates are engineer-hours, excluding shared rehearsal. M1 13, M2 25.75, M3 17.5. Total 56.25. With three people the longest individual queue is already 25.75 hours. Do not promise full completion in 15 hours. Confirm actual time left. P0 totals 2.5, 8.25 and 6 hours respectively. If less time remains, show the verified existing flows and disclose missing links.

1. **Before coding.** Approve ownership, invitation channel, conversion and credit rules, staff discretion, licence dates, parent scope and resource ranking. Decide if a paid cancellation yields account credit or refund. Freeze C0–C8 payloads and test examples. M2 coordinates one revision after 0004. Never use reset_demo on shared data.
2. **First parallel block.** After approval branch from agreed main into feature/final-staff, feature/final-owner and feature/final-ui. M1 secures trial outcomes and prepares allocation tests. M2 protects invoices and enrollment access, builds atomic activation and balance service. M3 removes mock-dependent integration paths, fixes enquiry actions and prepares role navigation. No speculative success screens. Use contract fixtures only inside tests.
3. **First checkpoint.** M2 merges approved identity, schema, credits and billing contracts into a team integration branch first. M1 connects conversion and automatic assignment next. M3 consumes working APIs in small screen groups. Owner account administration can wait if isolated staff/instructor credentials are provisioned. Keep unsafe reset disabled operationally. Reserve two hours for joint QA. If the full availability editor slips, present shift-based scheduling accurately.
4. **Second checkpoint.** Connect assessment/progress, absence and vehicle recovery, then reports. Defer licensing UI, full analytics, notification delivery, parent expansion, games polish and generative assistance if necessary. Do not claim these are complete. Merge to shared main only after review and a fresh test run. No push or release authorized here.

Critical path is activation → conversion → enrollment and invoice → authenticated booking → assessment → consistent balance and progress. The backend services and contracts exist; M3 still needs to connect the UI, and PostgreSQL concurrency coverage remains a release check.

## Test setup

Use [isolated restart instructions](../training/TESTING.md) with real API mode. Confirm VITE_USE_MOCKS=false, frontend 5183, API 8023/v1, health 200 and database identity before creating test records. Use four browser profiles. Avoid recording JWTs, invitation links and personal information. Use unique fictional data per rehearsal. No shared writes. The existing local demo roles were linked manually.

M1 runs training and CRM tests, M2 runs auth, money, migration and fleet tests, M3 runs npm.cmd run build and actual browser checks at 360px, 768px and desktop. All then run the complete backend suite, fresh Alembic upgrade and check, seed twice and separate-session PostgreSQL races. The standalone training_postgres script builds via metadata. Repeat the race assertions against migrated tables as a separate gate. Record commit, role, request ID, observed response, before/after counts and screenshots with secrets hidden.

## Browser acceptance matrix

These are intended tests, not passing results. Use /v1 unless noted. C references define owner, exact input, transaction, permissions, locking and errors. For every failed write require no partial record, clear feedback and a safe retry. Check browser Back, reload, stale tabs and double clicks. Other sessions must see changes after refetch without signing out.

| # | Role, precondition and browser action | API and expected persisted result | Next screen and negative case |
|---|---|---|---|
| 1 | Owner signs in and configures course, staff, instructor and car | C0 invitations, course PATCH, POST /instructors and /vehicles create linked unique rows | Staff sees eligible resources. Staff cannot change prices or grant roles |
| 2 | Instructor opens My Day and defines weekly hours, break and date exception | C1 PUT own windows, GET /availability excludes break | Staff grid updates. Reject editing another instructor or overlapping windows |
| 3 | Staff opens /enquiries, adds prospect details and email, marks contacted | Backend supports optional email and Staff update; apply migration `0010_enquiry_email` to the target database first; UI wiring remains pending | Keep email optional at enquiry creation and require confirmation before conversion |
| 4 | Staff selects trial time on contacted enquiry | C1/C2 POST /enquiries/{id}/trial creates prospect and one assigned trial, no enrollment | Staff sees assignment and instructor sees lesson. Busy slot returns 409 |
| 5 | Assigned instructor opens today's started trial and rates it | C2 POST /lessons/{id}/complete saves completed lesson and ratings | Reject wrong instructor, future start and incompatible skill |
| 6 | Staff returns to enquiries, refreshes | GET /enquiries reflects trial_done from same transaction | Convert appears only after completion. No-show permits retry without credits |
| 7 | Staff converts completed trial using confirmed identity | C3 `POST /enquiries/{id}/convert` accepts name, phone and email and passes identity into enrollment transaction; API tested | Reject missing/invalid email and identity collisions; no-show permits retry without credits |
| 8 | Staff issues invitation; Learner activates | Staff `POST /admin/invitations`, public `POST /auth/activate` consumes token | Expiry/reissue/replay and login are API-tested. M3 screens and email delivery are not implemented |
| 9 | Activated learner signs in on /login | POST /auth/login and GET /auth/me resolve profile, no new enrollment | /m/home shows own options. Staff URL denied. Disabled token rejected |
| 10 | Learner selects future date and time only | C1/C4 GET /availability and POST /lessons create one assigned booking, 20 → 19 | Show instructor and vehicle. Duplicate click cannot double charge |
| 11 | Staff checks /schedule, instructor opens /m/today on lesson date, learner reloads | GET /lessons and /instructors/me/today show same lesson ID and instant | No writes. Other instructor cannot see it |
| 12 | Assigned teacher completes started regular lesson | C2 completion changes booked to consumed once, remaining stays 19 | Staff and learner see completion. Repeat fails |
| 13 | Learner opens Skill progress, staff opens learner tabs | C6 GET progress displays 4/5, remarks and subsequent change after a second assessment | No writes. Another learner gets 404 |
| 14 | Learner books another lesson then selects Move more than three hours ahead | C4 PATCH /lessons/{id}/reschedule updates version and resources once | Old slot free, same credit. Stale version and occupied slot return 409 |
| 15 | Learner cancels separate bookings at 181, 180 and 179 minutes | C4 POST /lessons/{id}/cancel restores first two only. Eligible extra line reversed once | Staff and learner balances agree. Replay cannot restore twice |
| 16 | Staff records absence over future bookings | C5 POST /instructors/{id}/absences saves absence and replacement or attention flag | Both instructors and learner refresh. Preserve past feedback |
| 17 | Staff marks assigned car broken | C5 PATCH /vehicles/{id}/status creates event, excludes vehicle and replaces or flags | Schedule reflects new car. No spare must never fake success |
| 18 | Staff records INR 250.25 against untouched INR 8850 invoice | POST /invoices/{id}/payments writes one receipt and leaves INR 8599.75 | Owner summary and dues agree. Reject changed replay and overpayment |
| 19 | Staff opens eligible licence record, books test and records outcome | C8 application and attempt persist once, reserve car, notify learner | Day 29 blocked, day 30 eligible if valid. Reject expired, test pass and fail separately |
| 20 | Two authorized sessions compete for instructor, car and learner in separate runs | POST /lessons returns one 200 and one 409 per conflict. Exactly one row. Adjacent accepted | Test foreign profile IDs, staff delete, learner invoices and cache after logout. No unrelated data |

## Screen coverage beyond the core path

- App.tsx and shared layouts own deep links. Test /, /login, fallback, /overview, /enquiries, /learners, /learners/:id, /billing, /billing/invoices/:id, /schedule, /m/today, /m/home, /m/road-rush and /p/:token. Staff must not be sent to learner-only practice.
- In modules/front-office/pages verify learners-page.tsx and billing-page.tsx search, no results and retry. invoice-detail-page.tsx and components/record-payment-dialog.tsx must preserve a payment key across uncertain retries and invalidate invoice, dues and summaries. Verify server errors before success toasts. Check parent-view-page.tsx with invalid and valid limited links. In road-rush-page.tsx test both vehicle choices, session creation, answer, explanation, finish, saved stats and replay.
- In modules/training test InstructorPanel.tsx owner creation and empty unassigned list, Training.tsx extra-price confirmation and Stop moving, AssistantWidget.tsx signed-in responses and failed request. Ensure keyboard reachability, readable dates and no clipped actions. Document optional features separately.

## Go/no-go

Demonstrate the connected journey only after a fresh learner can go from a completed trial to first login, a booking and recorded feedback without manual database edits. If blocked, demonstrate existing accounts explicitly, disclose simulated trial time in prior tests, and separate local evidence from shared deployment. No unresolved data leakage, double booking, duplicate charge or fabricated dashboard is acceptable for release.
