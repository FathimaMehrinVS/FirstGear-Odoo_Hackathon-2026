# Final integration development log

## 2026-12-19 — CRM identity and Staff/Owner integration

### What changed in this pass

- Added a nullable `Enquiry.email` field. Optional capture keeps older or early-stage enquiries valid. Staff can add or edit the email later; when linked to a prospect without an activated account, the email is synchronized to that prospect.
- Extended the conversion request with optional `full_name`, `phone`, `email`, `course_id` and `primary_instructor_id`. Conversion resolves the confirmed identity from the request or saved records, validates it, and passes the exact `{full_name, phone, email}` contract into the existing enrollment service. It preserves the existing transaction, invoice/receipt creation and idempotent retry behavior.
- Added a nullable-column Alembic revision `0010_enquiry_email` after merge head `0009_merge_heads`. This is only a local migration file; it has not been applied to shared Supabase.
- Made enquiry creation, contact/email updates, trial scheduling and conversion Staff-only. Owner retains read-only enquiry/schedule/finance oversight. Owner cannot routinely book, cancel or reschedule lessons or create instructor absences. Staff and Learner schedule mutations remain available; Instructor completion and Instructor availability remain available.
- Learners may read only their own invoice list/detail. Billing writes stay Staff-only. The existing one-time learner invitation/activation system remains the sole account setup flow; successful activation updates the conversion receipt.
- Updated the synthetic test-seed utility to use Staff for lesson and licence-test bookings, because routine schedule writes are no longer an Owner permission.

### Why and how

The original HTTP conversion path discarded the confirmed email even though the enrollment service already accepted an identity object. A fresh prospect therefore could not be converted into an account. The CRM route now passes a validated identity into the existing service call. The prospect, enrollment, invoice and conversion receipt are committed together; exceptions roll back the transaction. An enquiry lock plus the receipt's unique enquiry key makes retries stable. PostgreSQL-specific simultaneous requests still require a dedicated PostgreSQL race test.

Staff issues a one-time activation grant only for a linked active learner with an active enrollment and matching email. The token is returned once and only its digest is stored. It expires, is consumed once and can be invalidated by reissue. The learner chooses a password; backend bcrypt hashing and activation update the linked receipt. No temporary password or second auth pathway was added.

### Files changed in this implementation pass

- CRM model/schema/router/service, scheduling router/service, billing router and existing learner/auth/enrollment/fleet/licensing boundaries.
- `backend/alembic/versions/0010_enquiry_email.py`.
- `backend/scripts/seed_workflow_test_data.py` and CRM, billing, scheduling, seed, role and HTTP integration tests.
- `API_CONTRACTS.md`, `CONVERSION_WORKFLOW.md`, `FRONTEND_HANDOFF.md`, `ROLE_PERMISSIONS.md`, `OWNER_STAFF_BOUNDARIES.md`, `TEST_RESULTS.md` and this log.

### Tests and limitations

- The end-to-end API test uses signed JWTs for Staff, Owner and Instructor, then activates and logs in a new Learner. It verifies trial completion, conversion, receipt replay, invitation expiry/reissue/replay, learner-owned enrollment/credits/invoice and booking visible to the assigned Instructor.
- Focused CRM, API workflow and seed suites: 27 passed, one Starlette/httpx warning. Complete backend suite: 126 passed, one warning in 59.62 seconds. Frontend TypeScript (`tsc -b`) passed; no UI was modified.
- Tests use in-memory SQLite. Local PostgreSQL accepts connections, but `psql` required a password and no isolated test credentials were available; the attempt was cancelled without querying or writing data. No shared Supabase writes or migrations were performed. PostgreSQL locking, exclusion-constraint races and browser end-to-end coverage remain pending.
- M3 still needs the enquiry email fields, conversion confirmation body, invitation action and learner activation screen. The API does not send invitation email.

### Commit status

These changes are uncommitted by request. Existing commit history is untouched; no staging, commit, push or merge was performed.

## 2026-12-19 — Learner activation, role boundaries and workflow audit

> Historical audit snapshot. The current implementation and updated role/API contracts are recorded in the newer entry above; the findings below describe the state before this integration pass.

### What was implemented

- Committed the login submission guard as `3a1fc71` (`fix(auth): guard against overlapping login attempts`). A synchronous ref prevents double-click/race submissions. The frontend production build had passed after that change.
- Continued M2 backend role separation in `auth/admin.py`, `billing/router.py`, `enrollment/router.py`, `enrollment/service.py`, `fleet/router.py`, `learners/router.py` and `licensing/router.py`: learner invitations, enrollment and billing mutations, learner profile edits and licensing writes are Staff operations; fleet administration remains Owner-only. This preserves shared service logic; it changes permission checks rather than creating duplicate owner/staff services.
- Learner activation now updates the matching `ConversionReceipt.activation_state` to `active`, so conversion retries return current activation state while retaining stable receipt IDs.
- M2 `activate_and_enroll` accepts optional `identity={full_name, phone, email}` from the M1 caller. It normalizes email/phone, validates contact fields, rejects conflicting users/learners and rejects changed identity on receipt replay. It updates the existing prospect inside the caller-owned transaction. The M1 CRM route does not pass these fields yet because M1 owns that API/schema.
- Added/updated tests for owner/staff denial and success cases, activation receipt update, conversion rollback, conversion idempotency and one-time learner activation.
- Added a regression assertion for the current missing-email conversion blocker: a completed trial without learner email returns 422 `CONTACT_REQUIRED` and leaves the prospect inactive/unlinked.

### Verified design and root cause

The backend has an existing conversion and activation design. M1’s CRM conversion service owns the outer transaction and calls M2 enrollment, invoice, optional licensing and receipt services. M2 provisions a pending login with an unusable password marker. Staff then issues a one-time activation grant; the learner chooses their password. The system stores a digest, expiration and bcrypt password hash, not a plaintext password.

The end-to-end fresh-prospect path remains disconnected: the enquiry schema/form records name and phone but no email; the trial flow also does not set email; conversion requires it; frontend `convertEnquiry()` sends an empty body and never calls learner invitation. Thus a normal new prospect fails conversion with `CONTACT_REQUIRED` before account/enrollment/invoice writes. M1 must extend its existing conversion contract and pass confirmed learner contact fields into M2 in the same transaction; M3 must collect them and call invitation/activation UI. No duplicate registration service was added.

The requested temporary-password design was not introduced. Existing one-time activation lets learners choose a private password and is safer than a staff-shared temporary password. It avoids plaintext credential exposure and a forced-first-login migration. Staff can reissue an unredeemed invitation with a fresh idempotency key; activated-account recovery uses the existing owner-assisted recovery endpoint.

### Tests and checks

- Focused role/auth/conversion tests: 19 passed, one Starlette/httpx deprecation warning.
- Complete backend suite after the final service change: 121 passed, one warning in 64.03 seconds. Focused conversion/auth integration: 6 passed, one warning.
- `GET http://127.0.0.1:8000/health` returned HTTP 200 with `{"status":"ok"}`. Config loaded as `postgresql+psycopg` and the database host suffix was `supabase.com`; this was read-only and no shared data was changed.
- No isolated PostgreSQL concurrency tests, shared migrations, Supabase writes or browser workflow tests were run.

### Files and current handoffs

- Backend and test files are modified in the working tree but not committed. The login commit is preserved. No push or merge occurred.
- Documentation: `ROLE_PERMISSIONS.md`, `OWNER_STAFF_BOUNDARIES.md`, `CONVERSION_WORKFLOW.md`, `API_CONTRACTS.md`, `FRONTEND_HANDOFF.md`, `TEST_RESULTS.md`, and this log.
- M1 owns CRM/scheduling routes and must restrict Owner operational writes, align conversion to Staff, and add verified prospect email to the existing conversion transaction.
- M3 owns all frontend files and must split role navigation, hide Owner payment/enrollment/CRM write controls, collect and confirm learner contact/course data, then connect the Staff invitation flow and learner activation UI.
- Course creation/policy management, full owner dashboards, admin audit logs/settings, automatic email delivery and owner-specific assistant analytics were not added and must not be represented as complete.
# 2026-12-19 — Staff conversion UI, learner activation and portal separation

### What changed

- Added optional email to enquiry creation and contact confirmation, and show linked trial timing/status from the lessons API.
- Added a conversion form that is available only after the trial is complete. It sends the confirmed name, phone, email and course ID to the existing conversion endpoint, then reloads learner, enrollment and invoice records for a visible receipt. Existing API errors for missing contact, duplicate identity and invalid state are explained in the form.
- Connected Staff invitation issuance/reissue to the existing one-time invitation endpoint. A raw activation URL is displayed only in the immediate page state and is not stored in local/session storage. Added a learner activation page that confirms passwords, handles invalid/expired/replaced/used invitation errors, and redirects to login after a successful activation.
- Split the navigation and route guards for operational Staff work and Owner administration. Owner payment recording and routine operational mutation controls are hidden. Added API-backed Owner dashboards/reports, course, invitation, instructor and fleet pages plus the Staff licensing page. Where the API has no staff directory or licensing test-outcome listing, the UI does not fabricate records.
- Reused existing training/calendar components and the premium visual language, adding responsive styles for the new conversion, activation, Owner and licensing panels.

### Why and how

Fresh prospects need a confirmed email before the conversion service can link their identity and create the enrollment/invoice within its existing transaction. Passing the full request body fixes the previous empty-body conversion call. The activation link follows the backend one-time token flow so learners choose their own password; the frontend does not make or store temporary passwords. Separate route checks improve navigation and hide irrelevant actions, while backend authorization still enforces actual permissions.

### Verification and limits

- `frontend/node_modules/.bin/tsc -b`: passed.
- `frontend/node_modules/.bin/vite build`: passed; Vite emitted a >500 kB advisory for the Road Rush chunk.
- `GET http://127.0.0.1:8000/health`: HTTP 200, `{"status":"ok"}`.
- Browser automation inventory reported local browser access unavailable; no authenticated demo account was provided. Therefore visual checks, all-four-role browser sign-in, API mutation flow, and responsive browser inspection are not verified. No shared Supabase writes were made.
- `0010_enquiry_email` remains an external migration dependency where the target database lacks the column. Staff directory and licensing test outcome APIs are also absent from the current UI contract.

### Files

Frontend files listed in `FRONTEND_HANDOFF.md`; this log and that handoff were updated. No commit was created; all changes remain in the working tree as requested.

# 2026-12-19 — Correct Owner Staff invitation role and activation copy

- Replaced the Owner invitation form's hidden role value with an explicit role argument selected by the Staff or Instructor section. The staff path always sends `role: "staff"` to `/v1/admin/invitations`.
- Made activation and post-activation login wording generic because the same backend activation endpoint serves learner, staff and instructor invitations. This avoids presenting a Staff invitation as learner account creation.
- Added `test_owner_staff_invitation_activates_as_staff`: it checks Owner invitation, one-time activation, login, and `/auth/me` role/profile identifiers.
- Verification: complete backend suite after adding this regression **127 passed, 1 warning**; the focused `test_owner_auth.py` suite **7 passed, 1 warning**; frontend TypeScript check and Vite production build passed (Road Rush chunk size advisory). The local health endpoint returned 200 earlier in this turn. Browser sign-in was not available in this session and shared Supabase was not modified.
- Files: Owner console, activation/login pages, `backend/tests/test_owner_auth.py`, and this documentation. No stage, commit, or push was performed.

# 2026-12-19 — End-to-end instructor invitation and email-confirmed activation

- Owner instructor invitations now include gender, shift, hourly rate, and vehicle qualifications. The invitation handler creates the pending `users` account and its `instructors` profile in the same transaction. This fixes the prior dead end where an activated instructor had no profile and `/auth/me` rejected instructor login.
- The shared activation form now asks for the email used by the inviter as well as new and confirmation passwords. `POST /auth/activate` requires the email and verifies it against the account before consuming the one-time grant. A mismatched email does not burn the valid link.
- Added API tests for an Owner-issued instructor invitation through profile registration, activation, login and `/auth/me`; and for email mismatch/retry behavior. Existing Staff/Learner activation tests now pass the email field.
- Verification: focused Owner auth + training integration **15 passed, 1 warning**; complete backend suite **131 passed, 1 warning**. TypeScript and Vite production build passed (existing Road Rush chunk size advisory). No shared Supabase writes.

# 2026-12-19 — Themed lesson cancellation confirmation

- Replaced the native browser `confirm()` used by lesson cancellation with a FirstGear dark modal that matches the existing dialog and button styles.
- The modal shows the lesson time and the backend-aligned three-hour late-cancellation rule, supports Escape and backdrop dismissal, and disables dismissal/confirmation while cancellation is in flight. The existing `/lessons/{id}/cancel` API mutation and cache refresh remain the action path.
- Frontend TypeScript check and production Vite build passed. Vite retains its existing large Road Rush chunk advisory. No backend or database behavior changed.

# 2026-12-19 — Simplify learner lesson booking

- Learners with exactly one active enrollment no longer see a course/enrollment selector. Learners with multiple active enrollments still choose one so the correct course duration and vehicle type govern availability.
- Learners now choose a date and preferred time only. Their booking request sends the start time and enrollment ID; the scheduling backend rechecks eligibility and automatically assigns an available qualified instructor and matching vehicle. Staff retain their resource selectors and manual assignment behavior.
- Frontend TypeScript check and production Vite build passed. Vite retains its existing large Road Rush chunk advisory. No backend assignment logic changed.

# 2026-12-19 — Orange styling for Owner business reports

- Updated Owner dashboard/report cards, report panel, filters and course breakdown to use the FirstGear orange accent consistently. Existing live API data and report interactions are unchanged.
- Frontend TypeScript check and production Vite build passed. Vite retains its existing large Road Rush chunk advisory.

# 2026-12-19 — Themed Owner report date controls

- Replaced the two native browser date inputs in the Owner business report with a custom calendar popover matching FirstGear's dark/orange styling. It supports month navigation, selection, today shortcut, outside-click and Escape dismissal, and reports the same `YYYY-MM-DD` values to the unchanged reports API.
- Made the report panel's orange top accent and border more visible. No metrics or API behavior changed.
- Frontend TypeScript check and production Vite build passed. Vite retains its existing large Road Rush chunk advisory. Browser visual inspection remains unavailable in this session.

# 2026-12-19 — Ground assistant answers in role-scoped database context

- The assistant now uses a lightweight relational RAG path: Groq first classifies the question to a role-allowed topic; FastAPI retrieves the matching schedule, billing, learner progress, licensing, or office summary through the signed-in role's scope; Groq then receives only that retrieved fact/context and the sanitized question to phrase a concise grounded answer.
- No database query or mutation is delegated to Groq. No broad table dump, SQL text, account ID, or unrelated records are sent. The server provides a deterministic database answer if Groq generation is disabled or fails. Static policy/help replies remain rules-based.
- Added tests for grounded prompt/context forwarding, email/number redaction, server role/topic context, and provider-failure fallback. Existing assistant isolation and read-only tests remain in use.
- Live checks with generic synthetic context: four NLP intents classified correctly (learner lesson count/fees, instructor today, Staff enquiries); grounded generation returned the supplied schedule time. Focused assistant tests: 8 passed. Complete backend suite: 134 passed, 1 warning.
- Limitation: intent coverage remains the configured FirstGear topics; this is database-grounded Q&A, not arbitrary SQL or open-ended search across every record.

