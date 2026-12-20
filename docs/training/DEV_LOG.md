# M2 development journal

Entries are chronological; each milestone records the date when it was performed. Paths are relative to backend/app unless specified. See [API examples](API_REFERENCE.md) for requests and [verification](TESTING.md) for test boundaries.

## Shared foundation

1. **e7434c8 — Runtime.** main.py discovers module routers so a teammate can add a module without editing a central list. core/config.py and db.py load settings and provide a SQLAlchemy session per request. core/common.py, errors.py and logging.py provide timestamps, paging, uniform errors and request identifiers. backend/requirements.txt lists dependencies. The first health test failed because SQLite connections are thread-bound. The test permits its connection to be used by the API worker. One test passed.
2. **49a2855 — Authentication.** modules/auth, core/security.py and core/deps.py separate password verification, token signing and access checks. A JWT carries an account ID. Reloading that account on every request lets disabled users lose access even before the token expires. The test client initially saw an empty SQLite database on a separate connection. StaticPool shares the fixture connection. Five tests passed across the runtime and four roles.
3. **0181f0a — Environment discovery.** Launching inside backend missed the root settings file. core/config.py now derives both file paths from the module location. Added the five training guides. Initial DNS resolution failed, then the Supabase pooler responded to a read-only health query. Five tests passed.

## Training records

4. **f054150 — Instructor profiles.** modules/instructors/{models,router,service}.py separates the login account from pay, shift and teaching qualifications. The roster omits pay. The shift check converts both timestamps to school time so a lesson starting before 13:00 cannot run past the morning boundary. Seven tests passed.
5. **2747f29 — Booking.** modules/scheduling/{models,router,service}.py and backend/tests/test_scheduling.py introduced availability, resource checks, retry keys and billing calls. The grid is a snapshot. Checking it again when booking prevents a stale screen from being treated as a reservation. PostgreSQL exclusions provide the final guard once migrated. Fourteen tests passed with simulated charges.

```mermaid
flowchart TD
    A[Lock active enrollment] --> B{Key already used?}
    B -->|Same request| C[Return existing lesson]
    B -->|Different request| D[409 conflict]
    B -->|New| E[Check shift and resources]
    E --> F[Flush lesson]
    F --> G{Extra or refresher?}
    G -->|Yes| H[Call M1 billing]
    G -->|No| I[Commit]
    H --> I
    H -->|Exception| J[Rollback]
```

6. **68132fd — Changes.** Scheduling derives remaining credit from purchased, scheduled and consumed lessons. This avoids two sources of truth. Late cancellation uses credit but releases the time slot. A version check prevents a stale form from overwriting a newer edit. Blocking moves inside three hours is a provisional decision to prevent bypassing cancellation rules. Eighteen tests passed, including both sides of the cutoff.
7. **63010a4 — Outcomes.** Scheduling added Skill and LessonSkillRating. Each skill appears at most once per lesson. Progress walks completed lessons in time order, retaining each skill's latest score and change. The assigned instructor can record a no-show instead. Nineteen tests passed.
8. **07db1b8 — Absences.** The scheduling service filters unavailable instructors, prioritizes preferences, locks a candidate and rechecks availability. If there is no substitute it preserves the booking and flags it. Added completed-hours and vehicle-use helpers. Twenty tests passed. Report integration remains unverified.

## Browser and training help

9. **9f46a3e — Browser session.** frontend/src/shared/auth provides AuthProvider, LoginPage and RequireRole. After login the browser requests the current profile to select a landing page. Keeping the token in memory requires a fresh login on reload. Query cache clearing avoids reusing another account's data.
10. **cf1d1b8 — Screens.** frontend/src/modules/training contains Training.tsx, routes.tsx, nav.ts and training.css. The booking form works from returned slots. Mutations invalidate cached data so balances, progress and lists reload. The isolated type check passed. The shared shell is pending.
11. **dc3b05e — Training help.** modules/assistant/router.py and AssistantWidget.tsx provide deterministic answers with source labels. IDs in a message cannot override the authenticated learner. Twenty-one tests passed including isolation and input length. No model inference is implemented.
12. **0b6ded8 — Mobile compatibility.** Training.tsx used randomUUID during rendering. Some phone browsers omit that function on a local HTTP origin, preventing even the dashboard from opening. getRandomValues now supplies a 16-byte booking key. Strict type checking and a 1,000-key smoke test passed. A physical phone test remains pending.

## Handoff

The final documentation review reconciled all five guides with the code. Live database connectivity was confirmed but required tables were not visible. The branch still needs M1's records, billing and UI shell and M3's migration and fleet integration. Check [the handoff order](INTEGRATION.md) before running the complete demonstration. Future changes should record the decision, affected files, tests and remaining gaps alongside the implementation.
## 2026-12-19 • Local UI preview

An absent frontend/package.json prevented npm startup. A temporary React and Vite wrapper mounts the existing M2 auth and training components, with a separate instructor API panel. Only documentation is tracked. The initial roster-to-learner shortcut returned to login during role changes. Navigating through login before switching fixed the preview wrapper. Rechecked the switch and verified the assistant's remaining count matched the staff screen. See README for local startup and TESTING for coverage.
## 2026-12-19 • M1 integration

Merged origin/feature/m1-front-office at 5827970 into the M2 branch in d2abe2e. M1 added a trial booking path with no enrollment. The previous scheduled lesson lookup required enrollment even for trial outcomes, blocking instructors. Scheduling now locks the linked enquiry and checks the CRM booking key before closing a trial. Training.tsx exposes the controls to instructors. The completion transaction advances only a scheduled enquiry to trial_done. Recording a no-show does not mark a prospect ready for conversion.

Added backend/tests/test_training_integration.py. Creating unrelated game tables initially failed on SQLite JSONB. Limiting the fixture to the tables under test kept production models unchanged. All 22 tests and the combined frontend build passed.
## 2026-12-19 • Active enrollment picker

Following bfe2547, scheduling/router.py and service.py now join M1's learners, courses and enrollments. Training.tsx displays names instead of requiring users to know numeric IDs. The server applies ownership filters before returning rows. test_training_integration.py exercises staff visibility, learner isolation and completed enrollments. All 23 tests and the combined frontend build passed.
## 2026-12-19 • Instructor management
Open Instructors and absences on Schedule. Staff and owners see names, shifts and qualifications. Confirming a leave interval in India time shows the number reassigned and IDs needing attention. Owners can register profiles for existing active instructor accounts.

Changed backend/app/modules/instructors/router.py backend/tests/test_instructors.py frontend/src/modules/training/InstructorPanel.tsx frontend/src/modules/training/Training.tsx frontend/src/modules/training/training.css and all five training notes. The panel is mounted in Training.tsx and invalidates roster, lesson and availability queries after changes. The account list excludes linked profiles. This supersedes the preview-only controls. 23 tests passed with one warning, including owner visibility, disappearance after registration and staff denial. TypeScript and Vite production build passed. See API_REFERENCE for examples. Git subject — feat(training): manage instructor profiles and absences from the schedule
## 2026-12-19 • Training seed data
The demo seed creates ten qualified instructors and five skills each for cars and scooters. Stable account emails and skill codes prevent duplicates. Existing profiles and passwords remain untouched. SQLite uses an integer user key for automatic IDs while PostgreSQL keeps BIGINT.

Changed backend/app/modules/auth/models.py backend/scripts/seed_training.py backend/tests/test_training_seed.py and all five training notes. M3 should call scripts.seed_training.seed_master(db) in the demo seed transaction before scheduling. Set FIRSTGEAR_DEMO_PASSWORD privately in the runner environment (12 or more characters, up to 72 UTF-8 bytes). Instructor emails run from instructor01@firstgear.test to instructor10@firstgear.test. The caller commits or rolls back. Never run against production. 24 tests passed with one warning. SQLite checked missing password rejection, bcrypt verification, repeat execution, preservation of edited names and caller rollback. No shared database writes. Instructor panel commit d011549. See API_REFERENCE for examples. Git subject — feat(training): seed demo instructors and driving skills without duplicates
## 2026-12-19 • Integrated security review
Fast-forwarded 6332da8 to M3 fe810f8, including 27 commits. M1 5827970 was already present. No develop branch. Baseline 38 tests passed. Core dependencies now require active profile records, use fixed parameterized queries and avoid repeating the profile lookup. Production configuration rejects weak example keys and wildcard origins. SQLAlchemy hides parameter values. Production disables API docs and the M2 training seed. 40 tests passed including revoked profiles, invalid tokens and production guards. Bandit B608 cleared. B105 points to the public token type bearer, not a password.
## 2026-12-19 • Fleet and schedule integrity

M2 now locks the vehicle with M3 get_vehicle and checks find_free_vehicles before saving, excluding the original reservation on a move. The day grid still batches resource reads. Enrollment lookup excludes deleted learners. Instructor progress access requires an assignment. A new standalone PostgreSQL check uses isolated schemas and two concurrent API clients. 55 pytest cases passed with one warning. Each resource race produced one 200, one 409 and one row. Adjacent inserts succeeded, all three direct overlaps were rejected. These are model-schema results, not Alembic coverage.
## 2026-12-19 • Cross-module regression suite

Following 57e76a4 (authentication and runtime) and 3a12e34 (resource locking and progress), backend/tests/test_training_integration.py now checks the financial handoff. Following one enquiry through a trial and conversion catches duplicate learner creation and broken foreign keys that separate module tests can miss. The test checks a partial payment of 250.25, a retry with the same key, overpayment rejection and cancellation reversal. A separate hour of refresher training costs 700 before tax, 826 with the fixture tax. Other-account requests check access using real IDs. The isolated suite reached 57 passes and one warning. This does not settle whether a refresher conversion should also generate an initial invoice. M1 needs to confirm that policy. Git subject — test(integration): verify learner payments and cross-account access
## 2026-12-19 • Teaching hours after reassignment

Following d1ea155, backend/tests/test_scheduling.py exercised a completed lesson followed by an absence. Repeat completion returned 409 and the later booking moved without changing feedback. The first run had 57 passes and one failure. SQLite dropped the offset when comparing an India-time report window to UTC bookings. In backend/app/modules/scheduling/service.py get_lesson_stats now normalizes both boundaries to UTC. The same test counts 0.75 hours for the original teacher and zero for the pending lesson. All 58 tests passed with one TestClient deprecation warning. This verifies the service helper only. Git subject — fix(training): normalize teaching hour report windows to UTC
## 2026-12-19 • Integrated handover after 55289e7

M1 801e05f and 5827970 already supplied trial contracts and authenticated routes. M3 brought registry 5d09cad, Alembic 6ee7cc1, extension 1e9cc35, vehicle migrations 1b3db1f and 646cd9b, availability e54d1df and API 04e9a9c through fe810f8. No conflicting edits. Startup produced 53 distinct module method/path pairs plus health. Shared SQLAlchemy metadata resolved 18 tables. A successful metadata test cannot prove an empty installation works. Alembic created only vehicles and its version table. Shared Supabase timed out. No shared migrations, seed or writes.

Updated README, API_REFERENCE, INTEGRATION, TESTING and this log. See TESTING for the 58-test result and local HTTP checks, INTEGRATION for billing, fleet, parent-link, browser dependency and deployment gates. The tracked development frontend settings contain public configuration and turn mocks on. Local environment files are ignored. Pattern and local-secret comparisons found no confirmed credentials in the reviewed history. This cannot establish provenance of every sample identity. No separate original problem PDF was visible under docs. Course checks used the supplied requirements and execution plan. Prior milestones describe earlier states. Git subject — docs(training): record integration and security verification
## 2026-12-19 • M3 migration recheck after 1dcc462

Fetched ten new M3 commits through 43c880b. Automatic approval review blocked merging the broader changes. Tested an isolated export instead. See TESTING for PostgreSQL evidence and INTEGRATION for reset hazards. The missing migration is resolved upstream by b245754. The shared runner ccbca97 and fleet seed ba2758a work with backend on PYTHONPATH. No shared change, reset, push or teammate edit. Git subject — docs(training): record M3 migration and concurrency review
## 2026-12-19 • Local M3 merge and rehearsal

Merged ten M3 commits through 43c880b in e395d6b without conflicts. The new schema lets us verify exclusion constraints on tables built by Alembic. Kept concurrency fixtures separate from the demo so simulated conflicts do not consume presentation slots. Updated README, INTEGRATION and TESTING and added DEMO.md with role steps, test inputs and failure cases. All 59 backend tests and frontend build passed. Shared database connectivity and visual checks remain open. Git subject — docs(training): document merged workflows and demo rehearsal
## 2026-12-19 · fix(billing): enforce enrollment access and reconcile lesson charges

B02–05. Enrollment routes reuse learner scope and the scheduling balance calculation. Manual course invoices must match an active enrollment and snapshot. Refresher conversion starts at zero and only booked hours add charges. Paid reversals still require reconciliation. Payment uniqueness recovery compares invoice, amount and method. Revenue uses one enquiry source per payment. Seven finance and training integration tests passed after committing fixture setup inside the test savepoint before expected rejection.
## 2026-12-19 · fix(seed): restrict demo resets and share one seed transaction

B12 and B07. From backend use python -m scripts.seed. FIRSTGEAR_SEED_ROLES=1 opts into owner, staff and a linked learner on local firstgear_demo or firstgear_test only. Existing instructor accounts come from seed_training. Reset validates local host, database, confirmation and server identity. Truncation and population share a transaction. One target validation test passed. No reset run.
## 2026-12-19 · feat(auth): provision learner accounts and secure owner invitations

B01 B07 B11 B13. Active enrollment with email reserves an inactive learner login. Staff must confirm a matching profile email and issue a 24-hour invitation. Without email complete the profile first. Owner staff/instructor invitations, account state and pricing routes reuse JWT guards. Login and activation have an 8 KiB body cap and 20 requests per client per minute per process. Parent links now rotate, expire and can be revoked. Migration 0005 adds access grants and unique lesson charges. Ten targeted tests passed. Fresh PostgreSQL upgrade and Alembic check passed. Historical seed initially consumed every unlinked account. Opting historical imports out of provisioning allowed two runs with stable 13 accounts and 18 vehicles.
## 2026-12-19 · feat(fleet): recover future bookings and deliver scoped notifications

B06 B09. Both vehicle update routes now take broken or servicing vehicles offline. Full schema logs an event, uses scheduling.choices to select a spare, or flags unresolved future slots. Minimal legacy fleet-only databases retain status updates without recovery. Existing unique dedupe_key backs in-app payment and fleet notifications with authenticated inbox and receipt marking. Initial legacy test failed when updates were blocked on partial schemas. All ten targeted tests passed after preserving offline status changes. M1 can replace the adapter with reassign.
## 2026-12-19 · feat(owner): connect licence attempts and operational reports

B08 B10. New licensing handlers reuse CRM conversion, existing computed eligibility, training resource checks and test_day lessons. The attempt links back to enrollment via application so ordinary booking commands cannot alter it. Owner read models aggregate actual payments, dues, teaching and fleet events. Learner dashboard composes scoped training reads. Full suite 72 passed with one warning. A private PostgreSQL rehearsal included account activation, licence issue, resource booking and owner reporting. Payment and booking races passed. See API_REFERENCE for paths.
## 2026-12-19 · feat(enrollment): persist idempotent trial conversion receipts

C3 handoff for M1. activate_and_enroll verifies the completed trial, contact and identity, then provisions with the caller's transaction. The CRM route now calls this helper and updates enquiry status in the same transaction. Migration 0007 extends conversion_receipts with the licence application ID and captured activation state. Tests verified invoice-failure rollback, replay after another enrollment, preserved retry state, and migration upgrade/downgrade. No shared database migration was applied.
## 2026-12-19 · feat(learner): quote booking credits and gate parent sharing

B03 B11. Added scoped credit_snapshot with optional enrollment lock and tax-inclusive next price. Parent access defaults off until reviewed and omits financial data. Tests cover pricing and access, disabled sharing, expiry and revocation. Full suite 73 passed, one warning. See TESTING and INTEGRATION for PostgreSQL evidence and remaining team work.
## 2026-12-19 — FirstGear workspace styling

The signed-in screens now reuse the public site's showroom photo, warm orange controls and dark panels. The screen-only styles in frontend/src/workspace.css load after theme.css in main.tsx so print styles remain independent. StaffLayout adds mobile navigation and FrontOfficeHome links to enquiries and scheduling. Training.tsx derives totals, filters and the next lesson from fetched records. Instructor results cover the current day. Skill bars show the existing score out of five. No API or schema changes.

After removing an unused PageHeader import, npm run build passed TypeScript and Vite. The mock preview returned HTTP 200 for /overview, the stylesheet module and the showroom PNG. Browser attachment timed out. Still check desktop and phone layouts, long names and balances, schedule filters, and authenticated learner and instructor views with live data.
## 2026-12-19 — use live APIs and open enquiry shortcuts directly

Removed the preview bypass from App, login, Road Rush and the front-office service. A failed request now stays visible instead of using sample records. Dashboard enquiry actions pass state to open the form. Course choices come from GET /v1/courses. TypeScript passed after removing an unused score binding. Parent sharing still needs privacy and availability fixes.
## 2026-12-19 — protect financial data and manage expiring links

Learner routes, schemas and service limit GET /v1/parent/{token} to read-only progress, next lesson and licence stage. The previous response exposed invoices and failed the privacy test. GET /v1/parent-sharing checks the school setting. Staff and owners can POST or DELETE /v1/learners/{id}/parent-link. Creation replaces the prior grant. Learner detail shows a countdown for the newly issued link. Raw URLs are not saved in the learner record. Enable PARENT_LINKS_ENABLED=true in the server environment only for schools allowing sharing. Five owner auth tests passed on SQLite including replacement, expiration, revocation and privacy. TypeScript passed.
## 2026-12-19 — paginate records and show live course and billing summaries

GET /v1/learners?limit=25&offset=0 and GET /v1/learners/{id} now group active and completed enrollments, completed course lessons, upcoming schedules and non-void invoice balances. Separate grouped queries prevent double-counting and hide balances from instructors. The learner page resets pagination on search. Fixed serialization of zero progress and committed fixture data before testing denied access. TypeScript passed and nine SQLite workspace, finance and training integration tests passed.
## 2026-12-19 — add profile updates and owner-assisted password recovery

PATCH /v1/auth/me changes the account display name and phone only. POST /v1/auth/password checks the current password. POST /v1/admin/recovery requires an owner password and a different active account email. Hand the code privately to the verified person for POST /v1/auth/reset. Existing access grants store only the digest and expire after 24 hours. There is no email delivery or self-recovery for a sole owner. Session versions change with credentials so existing users must sign in again after deployment. Updated test token creation and login limits. Fifteen SQLite tests passed across login, profile, notifications, password change, recovery and learner access for all four roles.
## 2026-12-19 — connect account menus and notification inbox across roles

The staff sidebar opens account settings. All four dashboard headers now offer a profile dropdown, password changes, sign out and a bell. The inbox pages through GET /v1/notifications and PATCHes /v1/notifications/{id}/read. Owner recovery codes stay in a temporary dialog. Forgot password on the login form accepts a code. Road Rush links back to My training. npm run build passed. Live browser role journeys still need visual testing.
## 2026-12-19 — restore overview queries and normalize parent expiry

A browser run with temporary SQLite accounts caught an invalid SQLAlchemy in__ call on overview and a naive UTC timestamp causing an early countdown. Corrected the invoice query, returned timezone-aware expiry and counted completed lessons separately from used credits. Added a regression test covering dashboard routes for all roles. Seven focused tests and TypeScript passed.
## 2026-12-19 — link the front office breadcrumb to the dashboard

The previous breadcrumb was plain text. In StaffLayout the first segment now links to /overview and the final segment announces the current page. TypeScript passed.
## 2026-12-19 — add floating role-aware chat with optional Groq routing

Moved help into the staff and mobile shells. The server selects read-only queries for each role and labels every reply. Groq rejected the initial model and successfully classified a generic question using openai/gpt-oss-20b. The local configuration now leaves Groq off with a blank key placeholder. Fixed a fallback that confused school dues with an individual balance. All 81 SQLite tests passed, npm run build passed, and browser checks verified role dashboards, parent expiry, navigation and two local database answers. See TESTING.md for scope.
## 2026-12-19 — scope assistant answers and launcher by role

Learner prompts now say “My upcoming classes”, and the answer lists up to five future scheduled lesson times from that learner’s own records. Instructor today/next answers remain filtered to assigned lessons. Office users see school schedule and office metrics. The status endpoint sends a different suggestion list for learner, instructor, staff and owner roles, and the UI introduction and fallback questions match that role. This keeps the model (when enabled) limited to the authenticated role’s allowed topic names while all database answers remain server-side.

The launcher now appears on office overview, enquiries, schedule and billing, plus learner and instructor training pages. It is hidden from learner and invoice detail pages, Road Rush, login, and parent pages. The previous malformed quote in a fallback prompt was repaired during the edit. Files changed: `backend/app/modules/assistant/router.py`, `backend/tests/test_scheduling.py`, `backend/tests/test_workspace.py`, `frontend/src/modules/training/AssistantWidget.tsx`, `frontend/src/App.tsx`, `frontend/src/shared/layouts/staff-layout.tsx`, `frontend/src/shared/layouts/mobile-layout.tsx`, and assistant workspace documentation. Focused backend tests: 33 passed; full backend suite: 93 passed with one existing Starlette deprecation warning. `npm.cmd run build` passed TypeScript and Vite. Live Supabase checks confirmed role-specific suggestions and scoped learner schedule answers for all four authenticated roles.
# Assistant scope and workflow seed hardening • 2026-12-19

This follow-up preserves commit `0d92335` and adds safety and workflow coverage on top of it.

- **Assistant permissions:** Added regression checks in `backend/tests/test_workspace.py` and instructor schedule isolation in `backend/tests/test_scheduling.py`. Four roles are tested with malicious read-only assistant prompts; responses do not issue actions, record counts remain unchanged, and invalid sessions are denied. Learner schedule queries remain learner-scoped; instructor queries use assigned lessons. Staff and owners are permitted school-level topics according to the assistant role configuration. Frontend visual confirmation in this run covered the owner workspace only.
- **Seed coverage and isolation:** `backend/scripts/seed_workflow_test_data.py` now models four demo instructors, linked learners, instructor shifts, trials, regular lessons and ratings, invoice/payment records, absences and reassignment, and licensing/test booking where configured reference data allows it. Existing accounts, passwords, courses, vehicles, and previously existing invoices are left alone. Seed writes use one transaction. Demo passwords must be set through `FIRSTGEAR_DEMO_PASSWORD`; no default secret is embedded.
- **Remote authorization contract:** remote application requires a direct exact Supabase project ref, matching successful dry-run receipt and SHA-256, command-line authorization, and `FIRSTGEAR_ALLOW_SUPABASE_SEED=I_APPROVE_INSERT_ONLY`. An insert-only contract is checked before a transaction begins. No remote apply was run. A Supabase dry run could not be performed in this sandbox because Python's compiled dependency load was denied before connection establishment.
- **Verification evidence:** Prior isolated PostgreSQL run applied migrations, seeded once, and confirmed an idempotent second plan; resource concurrency tests covered instructor, learner, and vehicle conflicts. In this sandbox, `/health` and `/login` return 200 and TypeScript passes. A fresh backend suite could not load `_pydantic_core` because of an access-denied error. These current run limits are recorded in `TESTING.md`.
- **Pending:** rerun the full backend suite and Vite production build in a usable local environment; run Supabase dry-run read-only; visually inspect all routes and roles; execute the end-to-end CRM-to-license workflow in the current app after confirming an isolated test dataset; address any missing M1 account-link/conversion UI and M3 fleet/licensing reference dependencies.
# Demo seed password alignment

Regular local demo seeds now use `First Gear-123` for newly created owner/staff/learner roles and training instructors through `scripts/demo_credentials.py`. The guarded synthetic workflow seed retains its explicit `FIRSTGEAR_DEMO_PASSWORD` requirement; set it to the same password when creating those demo accounts. Existing account hashes are preserved, so Supabase records created earlier keep their previous password until manually updated. Bcrypt salts remain random per hash by design; verification checks the plaintext against the salt embedded in each stored hash. Tests cover default and override behavior and preservation of existing hashes.
# 20 December 2026 · Learner licensing visibility

Added a read-only licensing panel to the learner training dashboard and a Licensing tab to the staff learner record. Both use the existing `GET /v1/licences` API; the backend already scopes learner responses to the signed-in learner. The UI shows application stage, learner licence number and dates, expiry warnings, eligibility date, and driving test attempts. It has loading, API error/retry, and no-application states. It does not add licensing mutations or duplicate the staff licensing workflow.

Files changed: `frontend/src/modules/training/Training.tsx`, `frontend/src/modules/training/learner-training.css`, `frontend/src/modules/front-office/pages/learner-detail-page.tsx`, and the root `README.md`. The panel reuses the learner theme and existing API client. `npm run build` passed TypeScript and Vite (1,742 modules); Vite still reports the existing large Road Rush chunk advisory. The focused backend licensing test could not load `pydantic_core` in this environment (`DLL load failed: Access is denied`), so no new browser or live database workflow is claimed as verified. The existing API and backend tests are unchanged.
