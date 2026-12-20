# FirstGear integration checklist

## Workflow seed and assistant status • 2026-12-19

The role-aware assistant is mounted only in its intended workspaces and derives answers through role-scoped database services. Learner and instructor schedule access is scoped; staff/owner office topics are school-level. The assistant cannot invoke write actions. Tests cover all four roles and invalid sessions. Browser visual validation in this pass covered the owner only.

The extended seed supports synthetic role accounts, instructor shifts, linked learner accounts, trial and regular lessons, lesson ratings, invoices/payments, absences/reassignment, and licensing where the production schema and active reference data support it. It never resets existing passwords or modifies courses, fleet rows, or existing invoices. Use a disposable isolated PostgreSQL database first. Remote writes require exact Supabase project identity, a successful dry-run receipt/hash, `--authorize-supabase-seed`, and `FIRSTGEAR_ALLOW_SUPABASE_SEED=I_APPROVE_INSERT_ONLY`; this authorization was not exercised and no shared writes were made. Current sandbox access prevented a new Supabase dry run. See [Testing](TESTING.md) for exact verification limits.

## 1. Agree on the runtime and schema

M2 supplies `app.core.db.Base`, `SessionLocal`, `get_db`, `app.core.deps.get_current_user` and `require_roles(*roles)`. Each module exposes a FastAPI `router` from `app/modules/<name>/router.py`. The app factory adds /v1 once. Keep router prefixes relative to that base. Use one request session and let the outer route commit. Raise an exception on failure so get_db can roll back.

M3 owns app/models.py and Alembic. The registry discovers the following six models against the same Base.metadata used by migration discovery. Import all foreign-key targets at runtime and before generating migrations. Importing routers alone is insufficient if a target model has not been loaded.

| Import from | Class | Table |
| --- | --- | --- |
| app.modules.auth.models | User | users |
| app.modules.instructors.models | Instructor | instructors |
| app.modules.instructors.models | InstructorAbsence | instructor_absences |
| app.modules.scheduling.models | Lesson | lessons |
| app.modules.scheduling.models | Skill | skills |
| app.modules.scheduling.models | LessonSkillRating | lesson_skill_ratings |

```mermaid
erDiagram
    USERS ||--o| INSTRUCTORS : identifies
    INSTRUCTORS ||--o{ INSTRUCTOR_ABSENCES : records
    INSTRUCTORS ||--o{ LESSONS : teaches
    LEARNERS ||--o{ LESSONS : attends
    ENROLLMENTS |o--o{ LESSONS : covers
    VEHICLES |o--o{ LESSONS : assigned
    LESSONS ||--o{ LESSON_SKILL_RATINGS : contains
    SKILLS ||--o{ LESSON_SKILL_RATINGS : measures
```

The schema permits nullable enrollment and vehicle IDs. Regular booking requires both. A CRM trial can have no enrollment. M1 supplies learners, enrollments and courses. M3 supplies vehicles. Include learner and instructor account links in seed data for /auth/me.

## 2. M3 migration review

Enable btree_gist before creating the three GiST exclusions. Generate, inspect and apply the Alembic revision through M3's workflow. Verify the generated SQL explicitly, since autogeneration can miss custom constraints. Do not duplicate constraints already created by the table definition.

Each exclusion compares the resource ID using equality and `tstzrange(starts_at, ends_at, '[)')` using the overlap operator `&&`. Use timezone-aware columns. Apply only to scheduled and completed rows. The opening bracket includes the start and the closing parenthesis excludes the end, so adjacent lessons can share a resource.

| Required name | Equality column | Additional condition | Error code |
| --- | --- | --- | --- |
| ex_instructor_overlap | instructor_id | — | INSTRUCTOR_BUSY |
| ex_learner_overlap | learner_id | — | LEARNER_BUSY |
| ex_vehicle_overlap | vehicle_id | vehicle_id IS NOT NULL | VEHICLE_BUSY |

The exception handler depends on these names. Verify after migration with a read-only query.

```sql
SELECT conname, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = to_regclass('public.lessons') AND contype = 'x';
```

## 3. Connect M1 records and billing

The scheduling service currently reads these columns directly.

- learners — id, user_id, prefers_female_instructor. Each learner account must resolve to one profile.
- enrollments — id, course_id, learner_id, status, lessons_total. Use active status and the purchased lesson count.
- courses — id, lesson_minutes, vehicle_type (car or scooter), is_per_lesson. Provide a positive duration.

M1 supplies both callables in `app.modules.billing.service`:

- `add_lesson_charge(db, enrollment_row, lesson)` on extra or refresher booking after flush.
- `void_lesson_charge(db, enrollment_row, lesson)` on an early cancellation of a paid lesson.

The enrollment argument is a SQLAlchemy result row with e.* and the joined course and learner fields listed above. The lesson is a mapped Lesson instance. Resolve pricing from M1 data. Return values are ignored. Use the same session without committing. A missing module raises BILLING_UNAVAILABLE. M1 now provides both functions. The integrated SQLite test checks the invoice amount and charge reversal.

## 4. Connect M3 fleet and reports

Today M2 reads vehicles.id, vehicle_type, status and deleted_at. Only active, undeleted, matching vehicles are offered. The day grid batches reads. Booking and moves lock the vehicle through get_vehicle(lock=True) and call `find_free_vehicles(db, vehicle_type, start, end, exclude_lesson_id=None)` returning eligible vehicles with IDs. A move must ignore its own old reservation. Confirm status and availability again at write time.

Available functions in `app.modules.scheduling.service`:

| Signature | Result and caller responsibility |
| --- | --- |
| get_availability(db, actor, eid, day) | Date to slot dictionaries. Each includes a start, instructor IDs and vehicle IDs |
| book_lesson(db, actor, req, idempotency_key, lesson_type=None) | Returns Lesson. req requires enrollment_id, starts_at, instructor_id, vehicle_id. The caller authorizes the actor and commits. Internal type overrides require caller validation |
| cancel_lesson(db, actor, lid, reason, now=None) | Returns changed Lesson. Use server time in production |
| reschedule_lesson(db, actor, lid, req) | Requires version plus the new slot fields and returns Lesson |
| add_absence(db, instructor_id, start, end, reason=None) | Returns reassigned and needs_attention ID lists |
| most_used_vehicle_id(db, enrollment_id) | Most frequent completed vehicle, lowest ID on tie, else None |
| get_lesson_stats(db, start, end) | instructor_hours mapping for completed lessons starting in the half-open reporting interval |

## 5. M1 browser integration

Use React Router, TanStack Query and Vite. M1 now mounts QueryClientProvider above AuthProvider from `src/shared/auth/auth-context.tsx`. Place the routes inside BrowserRouter. App.tsx already mounts the training screens directly. Do not register duplicate paths. The following is a mounting example, not an additional app entry point.

```tsx
import { AuthProvider } from "./shared/auth/auth-context"
import { routes } from "./modules/training/routes"
import { nav } from "./modules/training/nav"

function AppRoutes() {
  return useRoutes([...otherRoutes, ...routes])
}

<QueryClientProvider client={queryClient}>
  <BrowserRouter>
    <AuthProvider><AppRoutes /></AuthProvider>
  </BrowserRouter>
</QueryClientProvider>
```

Use nav entries by role. /login is public, /schedule is for staff and owners, /m/today for instructors and /m/home for learners. Mount LessonsTab and ProgressTab from `src/modules/training/Training.tsx` with numeric learnerId in M1's learner detail shell. The training page already includes AssistantWidget. The M2 picker queries active M1 enrollments and hides other learners from learner accounts.

## 6. Joint acceptance

Seed test accounts, profiles, active enrollments, skills and vehicles through the coordinated runner. Exercise one complete staff-to-learner workflow and run the concurrency cases in [Testing](TESTING.md). M2 provides the training seed function below. Migration and seed checks ran only on disposable local databases.
## Integrated CRM and billing

M1 calls scheduling.service.book_trial(db, actor, learner, course, starts_at, idempotency_key, pickup_address=None) with the key trial-enquiry-{id}. The unconverted trial has no enrollment. Completion loads the matching enquiry and course for validation. M1's conversion handles invoice creation. Licensing courses still need M3. The merged shell mounts the auth provider and schedule and mobile routes. The separate learner tabs still need M1 mounting.
## Instructor management
The panel is mounted in Training.tsx and invalidates roster, lesson and availability queries after changes. The account list excludes linked profiles. This supersedes the preview-only controls.
## Training seed data
M3 should call scripts.seed_training.seed_master(db) in the demo seed transaction before scheduling. Newly created demo accounts use `First Gear-123` by default. FIRSTGEAR_DEMO_PASSWORD can override it for isolated local/test databases only (12–72 UTF-8 bytes). Instructor emails run from instructor01@firstgear.test to instructor10@firstgear.test. The caller commits or rolls back. Existing account passwords are preserved by reruns. Never run against production.
## Historical release gates after M3 fe810f8

1. M3 must complete Alembic. On clean PostgreSQL 18, 0001_enable_btree_gist, 0002_create_vehicles and the single head 0003_vehicle_details created the extension and vehicles only, plus Alembic's version table. The registry discovers 18 mapped tables. Supply the other 17, invoice_no_seq, foreign keys, unique keys, indexes and all three exclusions above. Inspect the target schema first to avoid collisions with existing tables. Test on an empty database, then compare migrated metadata and run the race suite against a migrated copy. The current race script builds from models. Obtain approval before any shared change.
2. M1 should validate invoice learner against enrollment and derive package prices server-side in billing/service.py. Compare key, invoice, method and amount after a concurrent payment uniqueness error, just as on a normal retry. Resolve potential first-hour double billing on refresher conversion. Reconcile M1 lesson balance with M2 package-only usage. In crm/service.py restrict trial_done transitions to a completed trial. In learners/service.py add parent-link expiry and revocation and replace empty progress. Keep parent tokens out of access logs.
3. M3 should supply a demo-only runner. After migrations run M1 and M2 master data, fleet fixtures and linked accounts, then history and scheduled lessons. Re-run and check stable counts. Implement breakdown recovery for existing reservations and delivery of notices. The fleet status update alone only prevents new assignments. Licensing needs issue and expiry dates, 30-day eligibility, six-month validity, warnings, test bookings with resource conflicts, results and retests. The most-used vehicle helper is only a starting point. Add owner reports for collections, dues, conversion, payroll, costs and pass rates.
4. M1 should update React Router with a reviewed compatible patch, rebuild and mount the learner tabs. M2 should retest the integrated browser flow and mobile views after these changes. Keep assistant answers scoped to authenticated data. Generative help and automatic vehicle selection are optional.

## Render deployment proposal, untested

No deployment was performed. Use backend as the service root, install with python -m pip install -r requirements.txt and start with python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-access-log. Set APP_ENV=production explicitly, a random high-entropy JWT_SECRET, private TLS PostgreSQL DATABASE_URL and comma-separated explicit HTTPS CORS_ORIGINS. Do not supply demo credentials. Terminate HTTPS at the platform and limit login rate and body sizes. Run approved migrations once before starting traffic. Check /health and a protected query since SELECT 1 cannot verify schema readiness.

Build frontend with npm ci and npm run build, publish dist with SPA fallback to index.html, VITE_API_BASE_URL set to the HTTPS API ending in /v1 at build time. Verify the browser origin, preflight and a real login. Bearer headers reduce ambient cookie CSRF exposure. Browser storage still exposes tokens to injected scripts. Avoid unsafe HTML and restrict scripts at the hosting layer.
## Remote update • 19 December 2026 • M3 43c880b

This supersedes the missing-schema and missing-fleet-seed findings above for the remote snapshot only. Before the merge M2 ended at 0003. M3 revision b245754 adds 0004_shared_schema and the invoice sequence. The six new mapped tables cover vehicle events, fines, licence applications, test attempts, notifications and audit logs. Tables alone do not deliver those workflows.

After approved integration, compare existing deployment tables and alembic current before any upgrade. The migration creates tables and a sequence unconditionally. Avoid applying it blindly to a partially provisioned schema. For a fresh isolated database, from backend set PYTHONPATH to the backend directory and run python -m alembic upgrade head, python -m alembic check and python scripts/seed.py with private test configuration. Supply missing non-instructor accounts separately. Never run reset_demo.py on shared data. Its app.scripts.seed import does not match scripts/seed.py. APP_ENV=local alone cannot prove the target is disposable, and truncation commits before reseeding. M3 should fix the import, require a verified isolated target and keep reset and seed atomic.

## Current integration at e395d6b

M3 43c880b merged without conflicts. Local upgrade from empty to 0004 and repeated seed succeeded. All three exclusions passed concurrent API and direct database checks against migrated tables. No shared changes. Use [the demo guide](DEMO.md) for the merged app. Outstanding work includes verifying the actual Supabase revision, adding demo logins to the runner and completing the operational workflows behind the new tables.
## Final integration handover

Local main replaces the historical module ownership described above for M2 backend work. See [API reference](API_REFERENCE.md) for browser payloads.

- M1's POST /v1/enquiries/{id}/convert now delegates to enrollment.service.activate_and_enroll(db, actor, enquiry_id, learner_id, course_id, key, primary_instructor_id=None). The CRM service owns the transaction and changes enquiry.status together with enrollment, invoice, licensing and the unique per-enquiry conversion receipt. Require a confirmed profile email before handoff and a completed linked trial. Retries use the receipt's original IDs and activation state; they do not select the latest enrollment or return a raw parent token. Older conversions without receipts need reconciliation before replay.
- Current M1 enrollment calls create pending accounts when active learners already have email. Otherwise staff can update the profile and invite after conversion. An authorized operator must verify identity and hand the first token to the correct person privately. No email is sent. M3 should collect it only in the activation flow and never log it. Instructor activation also needs a profile before protected access.
- M1 owns booking writes. Call enrollment.service.credit_snapshot(db, actor, enrollment_id, lock=True) in that transaction and reject unconfirmed additional fees. Keep the established lock, balance and charge helpers. In-app events use notifications.service.notify(db, event_id, recipient_user_id, kind, entity_id). M1 still needs to emit regular lesson, instructor absence and outcome events. No SMS or external delivery.
- Fleet adapter calls existing scheduling.resources and choices, then locks an available spare. Replace fallback when M1 supplies scheduling.reassign(db, resource_type, resource_id, start, end, event_id). An unresolved future booking keeps its blocked vehicle and needs_attention flag. The dedicated event log needs the full migrated database.
- Licence attempts use a test_day lesson linked through licence_test_attempts.lesson_id. The lesson itself has null enrollment_id to prevent ordinary paid actions. M1 and M3 must distinguish test_day from trial when rendering these rows and keep test results in licensing routes. Licence cards show a 14-day expiry warning on read. No background reminder service or RTO submission. Compensation estimates use current rates and completed lesson hours, not historical payroll.
- M3 owns the four portal screens. Wire the new APIs, refresh role-scoped caches, and replace placeholder statistics. Parent financial fields are withheld. Activation controls, report filters, licence results and notification views need browser testing.
- Before any shared migration, inspect existing duplicate non-null invoice_items.lesson_id values and resolve through review. 0005 introduces uniqueness and hashed expiring grants. 0006 stores new conversion references. New constraints and demo credentials have never been applied to shared Supabase.
