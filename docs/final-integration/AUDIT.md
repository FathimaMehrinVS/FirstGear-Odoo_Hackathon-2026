# FirstGear · Final integration audit

19 December 2026 · local main ea22b68 · review only

Start with [contracts](SHARED_CONTRACTS.md), then the [integration order and acceptance gates](INTEGRATION_AND_TESTING.md). These plans replace the three initial checklists for review. Existing assignments remain effective until approved. Historical training notes describe the earlier division.

## Evidence and limits

- After fetch, local M2 contains M1 5827970, remote M2 6332da8 and M3 43c880b. M3 entered through e395d6b. Local main advanced from 81b78c8 to ea22b68 by fast-forward. No develop branch was listed. No source edits or remote updates.
- Reviewed the three checklists, team-ownership.md, execution plan and supplied final journey. The only tracked PDF was the 15-hour plan. The standalone problem statement could not be checked. Preserve scope until confirmed. The four seeded prices and durations match the supplied catalogue. The 30-day rule belongs to licence eligibility.
- Inspected FastAPI discovery, route guards, ORM models, service calls, Alembic, React routes, forms and client branches. On main 59 backend tests passed with one TestClient deprecation warning. Earlier on the same tree TypeScript and Vite passed. See [evidence and restart](../training/TESTING.md). Real API mode on ports 5183/8023 returned 200 for app HTML, App.tsx, health, four logins and scoped reads. Staff saw three enquiries and owner saw 18 vehicles, equal to local database counts. Learner saw four of five total lessons. Instructor saw one today. Read checks did not change shared data.
- Earlier isolated rehearsal passed enquiry, trial, completion with simulated start time, conversion, partial payment and retry, booking, stale move rejection and restored credit. Separate demo accounts were manually linked. This does not prove activation. Browser control unavailable, so click paths below are source traces. Device layouts, every button, all failure modes and fresh remote Supabase state remain unverified.
- Fresh PostgreSQL 18 through 0004_shared_schema produced 24 mapped tables, invoice_no_seq, 38 foreign keys and 63 public indexes. Alembic check passed. Seeds twice produced 10 instructors, 10 skills, 12 cars and six scooters, no linked non-instructor logins. READ COMMITTED races on instructor, learner and vehicle each yielded one 200 and one 409. Direct overlaps rejected, adjacent accepted. No shared migrations. Last shared connection timed out.

## Findings register

28 distinct planning items, not 28 reproduced failures. Each ID has its evidence, repair, owner, priority, estimate and tests in the linked plan. Source gaps are observed. Potential monetary impact, advisory reachability and simultaneous payment races need targeted tests.

| Category | IDs | Consequence |
|---|---|---|
| Broken or inconsistent transitions (6) | A01 A02 A06 B03 B04 B05 | Staff can set trial done. Trial recovery and durable conversion replay are incomplete. Two balance formulas, invoice identity checks and overlapping refresher pricing paths need reconciliation. |
| Missing capabilities (9) | A03 A04 B01 B07 B08 B09 B10 F05 F07 | No recurring availability, automatic regular allocation, learner activation, complete owner operations or supporting screens. |
| Disconnected surfaces (7) | A05 A07 B06 F01 F03 F04 F06 | Fleet status stops at new availability. Summaries omit labels, dashboard values are static, trial action conflicts with instructor flow and learner tabs are placeholders. |
| Additional access and operational risks (6) | B02 B11 B12 B13 F02 F08 | Instructor enrollment reads lack assignment checks. Parent bearer links, demo reset, login limits, mock bypass and dependency review need controls. |

- [M1 · 7 items](MEMBER_1_STAFF_INSTRUCTOR.md) · [M2 · 13 items](MEMBER_2_LEARNER_OWNER.md) · [M3 · 8 items](MEMBER_3_FRONTEND.md).
- Security priorities also include A01, B01 and B04. No exploit testing performed. Production guards and bcrypt exist. JWT in browser storage remains accessible to injected scripts. Previous history scan found no confirmed live secrets. Frontend development settings are public and enable mocks. Do not share parent URLs or tokens. Prior pip-audit found no known issues in the checked pins. Bandit flagged the public bearer type. npm reported one high and one moderate router finding. Recheck after changes.
- No automatic API removals. MERGE means share the balance implementation behind both URLs until clients migrate and contract tests agree. Preserve schema and access checks. DEFER means no new investment until scope review. Parent links are sensitive, so expiry and access restrictions cannot wait for feature expansion. Retain game endpoints for learner practice. No evidence justifies deleting models, packages or screens. FrontOfficePlaceholder appears unreferenced and training/routes.tsx duplicates direct mounting intent. Verify imports and route tests before any separate cleanup decision. No removals proposed now.
- M3 should remove only misleading controls after approval. Replace staff Mark done with server outcome, remove learner-only practice shortcut from staff overview, retain learner route. This requires A01 and role tests, no schema or game API deletion.

## Registered application operations

54 operations on 46 paths. FastAPI framework docs are excluded. KEEP retains current behavior, FIX corrects it, CONNECT supplies a consumer, EXTEND adds capability. IDs point to the controlling task or contract.

| Verb | Path | Decision | Reference |
|---|---|---|---|
| GET | `/health` | KEEP | C0 |
| POST | `/v1/auth/login` | FIX | B13 |
| GET | `/v1/auth/me` | KEEP | C0 |
| GET | `/v1/assistant/status` | KEEP | C6 |
| POST | `/v1/assistant/chat` | KEEP | C6 |
| GET | `/v1/courses` | EXTEND | B07 |
| GET | `/v1/enquiries` | KEEP | A01 |
| POST | `/v1/enquiries` | KEEP | A01 |
| PATCH | `/v1/enquiries/{enquiry_id}` | FIX | A01 |
| POST | `/v1/enquiries/{enquiry_id}/trial` | EXTEND | A02 |
| POST | `/v1/enquiries/{enquiry_id}/convert` | FIX | A06 |
| GET | `/v1/learners` | KEEP | C6 |
| GET | `/v1/learners/{learner_id}` | KEEP | C6 |
| PATCH | `/v1/learners/{learner_id}` | CONNECT | F04 |
| GET | `/v1/learners/{learner_id}/history` | CONNECT | F04 |
| POST | `/v1/learners/{learner_id}/parent-link` | DEFER | B11 |
| GET | `/v1/parent/{token}` | FIX | B11 |
| POST | `/v1/enrollments` | EXTEND | B01 |
| GET | `/v1/enrollments/{enrollment_id}` | FIX | B02 |
| GET | `/v1/enrollments/{enrollment_id}/balance` | MERGE | B03 |
| POST | `/v1/enrollments/{enrollment_id}/sign` | CONNECT | F05 |
| GET | `/v1/invoices` | KEEP | B04 |
| POST | `/v1/invoices` | FIX | B04 |
| GET | `/v1/invoices/{invoice_id}` | KEEP | B04 |
| POST | `/v1/invoices/{invoice_id}/payments` | FIX | B04 |
| GET | `/v1/dues` | CONNECT | B10 |
| GET | `/v1/instructors` | KEEP | A03 |
| POST | `/v1/instructors` | CONNECT | B07 |
| GET | `/v1/instructors/unassigned` | KEEP | B07 |
| GET | `/v1/instructors/me/today` | KEEP | A07 |
| POST | `/v1/instructors/{instructor_id}/absences` | EXTEND | A05 |
| GET | `/v1/scheduling/enrollments` | KEEP | C4 |
| GET | `/v1/availability` | EXTEND | A04 |
| GET | `/v1/lessons` | EXTEND | A07 |
| POST | `/v1/lessons` | EXTEND | A04 |
| GET | `/v1/enrollments/{eid}/lesson-balance` | KEEP | B03 |
| POST | `/v1/lessons/{lid}/cancel` | EXTEND | A02 |
| PATCH | `/v1/lessons/{lid}/reschedule` | EXTEND | A04 |
| GET | `/v1/skills` | KEEP | A07 |
| POST | `/v1/lessons/{lid}/complete` | EXTEND | A07 |
| POST | `/v1/lessons/{lid}/no-show` | FIX | A02 |
| GET | `/v1/learners/{learner_id}/progress` | CONNECT | F04 |
| GET | `/v1/vehicles` | CONNECT | F07 |
| POST | `/v1/vehicles` | CONNECT | F07 |
| GET | `/v1/vehicles/availability` | KEEP | C5 |
| GET | `/v1/vehicles/{vehicle_id}` | CONNECT | F07 |
| PATCH | `/v1/vehicles/{vehicle_id}` | CONNECT | F07 |
| PATCH | `/v1/vehicles/{vehicle_id}/status` | EXTEND | B06 |
| DELETE | `/v1/vehicles/{vehicle_id}` | KEEP | C5 |
| POST | `/v1/game/sessions` | KEEP | C6 |
| POST | `/v1/game/sessions/{session_id}/answers` | KEEP | C6 |
| POST | `/v1/game/sessions/{session_id}/finish` | KEEP | C6 |
| GET | `/v1/game/me/stats` | CONNECT | F01 |
| GET | `/v1/game/leaderboard` | DEFER | C6 |
