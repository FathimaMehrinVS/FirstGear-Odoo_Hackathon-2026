# MEMBER 2 LEARNER OWNER

Proposed handover · approval pending · 25.75 engineering hours before joint QA

Start with identity, enrollment access, credits and payment integrity. Own the migration chain. Call M1 for every assignment. Never reserve vehicles independently.

Paths relative to backend/app/modules unless a repository root is named. See [contracts](SHARED_CONTRACTS.md) for exact calls and [test cases](INTEGRATION_AND_TESTING.md) for sign-off. P0 blocks safe use of the affected flow, P1 closes core gaps, P2 follows the core rehearsal. No schema change unless stated here or in the linked contract. M3 makes no database changes.

## B02 · Enrollment reads lack instructor assignment checks

**P0 · 0.75 h · C4**

enrollment/router.py get_enrollment and get_balance check learner ownership only.

**Repair and acceptance**

Reuse assigned-lesson filtering from learners/service.py on both reads. Reject unrelated instructor IDs with 404. Test assigned, unrelated, self, staff and deleted profiles.

## B12 · Reset utility has broken import and unsafe target assumptions

**P0 · 1 h · C0**

backend/scripts/reset_demo.py references app.scripts.seed, trusts APP_ENV and commits truncation before reseed.

**Repair and acceptance**

Do not run. Require explicit disposable database allowlist, correct module imports and one rollback-capable transaction. Test refusal before connecting and failure rollback on a throwaway cluster.

## B03 · Two credit calculations can disagree

**P0 · 1.5 h · C4**

enrollment/service.py get_lesson_balance and scheduling/service.py balance use different lesson filters.

**Repair and acceptance**

Make one M2 balance function. Lock enrollment on changes. Exclude extras, trials and refresher. Test last-credit race, early and late cancellation, no-show, stale move, both read paths and instructor absence.

## B04 · Invoice identity and retry consistency need enforcement

**P0 · 2 h · C3, C4**

billing/service.py create_invoice accepts learner and enrollment separately. record_payment recovery after a uniqueness error lacks full replay comparison.

**Repair and acceptance**

Verify learner, enrollment and authorized price source. Lock invoice and compare invoice, method and amount on every replay. Test mismatched IDs, decimal totals, simultaneous key reuse across invoices and overpayment.

## B01 · Conversion cannot provision a learner login

**P0 · 3 h · C3**

learners/models.py user_id is optional. auth/router.py exposes login and me only.

**Repair and acceptance**

Link one verified identity to an existing prospect. Create inactive learner user when missing. Add expiring single-use activation digest and expiry via migration. Enable after bcrypt password setup. Test expired, replay, duplicate contact and cross-account denial.

## B13 · Login abuse controls are absent

**P1 · 1 h · C0**

auth/router.py login and core/config.py have no request throttling.

**Repair and acceptance**

Configure deployment rate and size limits with generic errors. Keep JWT checks, explicit HTTPS origins and production docs guard. Test expected 429, recovery and no credentials in logs.

## B05 · Refresher has two possible charge paths

**P1 · 1.5 h · C4**

billing/service.py create_course_invoice and add_lesson_charge can both price the first hour.

**Repair and acceptance**

Confirm per-hour policy. Generate a zero initial balance or apply a prepaid credit once. Key charge by lesson. Test conversion plus two hours, retry, cancellation, paid invoice adjustment and rollback.

## B06 · Breakdown blocks future use but leaves reservations

**P1 · 1.5 h · C5, C7**

fleet/router.py status change and fleet/service.py find_free_vehicles do not coordinate reassignment.

**Repair and acceptance**

Persist vehicle event and invoke M1 recovery. Retain maintenance exclusion, soft deletion and owner-only retirement policy where approved. Test spare vehicle, no spare, concurrent booking and replay.

## B07 · Owner setup and staff account management missing

**P1 · 3 h · C0, C3**

crm/router.py lists courses. auth/router.py lacks administration. scripts/seed.py does not provision all roles.

**Repair and acceptance**

Add owner-only staff and instructor invitations, disable action and course configuration. Preserve enrollment price snapshots. Seed disposable linked roles through opt-in local fixtures. Test staff denial, negative costs, disabled sessions and double seeding.

## B10 · Owner summaries and learner overview are disconnected

**P1 · 3 h · C6, C8**

reports/models.py lacks dashboard router. billing/service.py get_revenue_summary and scheduling/service.py get_lesson_stats supply partial totals.

**Repair and acceptance**

Add owner-only aggregate reads using actual payments, outstanding balances, hours, pay, fleet costs, conversion and pass rates. Compose learner schedule and progress from existing scoped reads. Test partial payment, void, zero denominator and unauthorized role.

## B11 · Parent access lacks expiry and complete progress

**P2 · 1.5 h · C6**

learners/service.py parent link and summary expose a bearer URL and empty progress.

**Repair and acceptance**

Pending scope decision, restrict fields, expire and revoke links using digest and expiry migration. Test expired token, revocation, unrelated learner and redacted logs. Keep feature gated until reviewed.

## B09 · No delivery of business notifications

**P2 · 2 h · C7**

notifications/models.py defines storage without integrated event consumption.

**Repair and acceptance**

Add durable recipient-scoped notifications and unique event-recipient key via migration. Test replay, failed booking rollback, unrelated user denial and recipient read state.

## B08 · Licence records have no operational routes

**P2 · 4 h · C5, C8**

licensing/models.py contains applications and attempts only.

**Repair and acceptance**

Use existing models for issue date, eligibility, expiry warning, attempt and outcome. Reuse most_used_vehicle_id and M1 resource checks. Coordinate test reservations with exclusions via migration. Test day 29/30, six calendar months, failure, retry, pass and unavailable car.
