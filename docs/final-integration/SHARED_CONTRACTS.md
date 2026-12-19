# Proposed backend and browser contracts

For approval before implementation. Existing routes are catalogued in [Audit](AUDIT.md). Names below are target Python interfaces unless labelled existing. No internal HTTP calls. M3 consumes only HTTP.

## Ownership transfer

| Existing path under backend/app unless indicated | Previous → proposed primary | Boundary |
|---|---|---|
| modules/crm including router, models, schemas, service | M1 → M1 | Enquiries, follow-up and conversion orchestration. Keep Course mapping here. M2 requests schema edits through M1 and owns course configuration service in modules/enrollment. Delegate existing public course read to that service. |
| modules/instructors and modules/scheduling | M2 → M1 | Profiles, shifts, lessons, allocations, absence, assessment writes, today and scoped schedules. M1 alone edits these files. |
| modules/learners, enrollment, billing, game | M1 → M2 | Identity linking, enrollment and credits, invoices, payments, parent scope and practice. M2 owns progress reads in learners/service.py. M1 keeps existing progress URL and delegates to M2 after tests. |
| modules/fleet, licensing, notifications, reports | M3 → M2 | Operational records, event handling and owner reads. Never reimplement assignment. |
| modules/auth, assistant, core, main.py | M2 → M2 | Account admin, runtime, JWT, CORS, error envelope and rules assistant |
| models.py, backend/alembic, scripts, tests/conftest.py, requirements, .env.example, deployment | M3 or module owner → M2 | Single migration coordinator, test fixture and seed entry point. M1 supplies model changes, M2 writes revisions after review. |
| frontend including App.tsx, shared/auth, layouts, API clients, modules, lockfile and styles | M1/M2/M3 → M3 | One writer for the entire React app. Preserve public URLs. |
| backend/tests | module owners → M1 for training and CRM, M2 for other backend tests | M1 owns test_training_integration.py and training_postgres.py. M2 reviews cross-service assertions. M3 owns browser tests. |

## Canonical rules

- Integer user_id identifies login. Never substitute learner_id, instructor_id or enrollment_id. Resolve actor from JWT on every call. One profile per linked user. Parent bearer tokens grant only a restricted summary. Owner manages accounts and configuration. Staff handles operations. Instructor sees assignments and records own outcomes. Learner sees own data. Validate record ownership after role checks. Use 401 for invalid login, 403 for forbidden action, 404 for out-of-scope records, 409 for stale state, busy resource or reused key, 422 for invalid data, 503 for unavailable dependency. Preserve {status,code,message,timestamp} and X-Request-ID. Do not return raw SQL or credentials.
- School timezone Asia/Kolkata. Send ISO 8601 with offset, persist UTC, render in school time. Schedule 06:00–20:00, quarter-hour starts, end within shift. Current trial duration is min(30 minutes, course duration). Preserve the three-hour move rule provisionally. Half-open intervals include start and exclude end.
- Enquiry new → contacted → trial_scheduled → trial_done → converted. Existing API can book directly from new. Allow lost before conversion, never by arbitrary status assignment. Proposed retry after cancellation/no-show returns to contacted. Trial uses learner and course before enrollment. Enrollment active → completed or cancelled. Unique active learner/course. Reserve lesson credit when scheduled, consume on completed/no_show/late_cancelled, release on cancelled. Moves retain credit. Trial, extra and refresher do not reduce package count. The 30-day licence wait never controls course duration.
- Lesson scheduled → completed, no_show, cancelled or late_cancelled. needs_attention is a flag. Preserve trial/course/extra/refresher types and existing reserved simulator/theory/test_day values. Only active undeleted vehicles qualify. in_service, breakdown and retired block new reservations. Invoice unpaid → partially_paid → paid, void only with a reconciled reversal. Store INR as fixed precision, return decimal strings. Seed base fees 3500 for 10×30, 7500 and 10500 for 20×45, 700 per refresher hour. Snapshot tax and price. Confirm how paid reversals and refresher conversion should work before changing invoices.

## Transaction protocol for all commands

One outer application command owns one SQLAlchemy session and one commit. Nested services flush for IDs and never commit. Refactor existing commit points only on touched paths. Roll back every mutation on failure. Lock affected records in a documented stable order, then revalidate. For mixed operations use ordered lesson IDs, enrollment, instructor, vehicle, invoice. Recheck affected lessons after locking. Retry transient serialization/deadlock failures only with the original key. Enforce unique action, actor and key plus payload comparison. Replay identical results, reject changed payloads. GET is read-only. Use existing version on moves. Preserve btree_gist, ex_instructor_overlap, ex_learner_overlap and ex_vehicle_overlap on scheduled/completed rows. Handle named violations as resource-specific 409s.

## Service boundaries and mandatory tests

### C0 · M2 identity and configuration

Existing POST /v1/auth/login {email,password} → {access_token,token_type}, GET /v1/auth/me → {id,role,full_name,learner_id,instructor_id}. Proposed owner POST /v1/admin/invitations → invite(db,actor,email,role,key) → {user_id,state}. No public role assignment. PATCH /v1/admin/users/{id} {is_active} and PATCH /v1/admin/courses/{id} {price,lesson_minutes,lesson_count} → updated row. Validate positive durations, nonnegative amounts and privileges. Lock user/course, preserve old snapshots. M1 creates profile on owner POST /instructors using unused instructor account. Test concurrent invitations, staff denial and next-request revocation.

### C1 · M1 availability and allocation

Instructor PUT /v1/instructors/me/availability → set_windows(db,actor,weekly,breaks,exceptions,version) → {version,windows}. Own profile only. Use weekday or school date plus start/end, reject intersecting periods and unresolved reservations. Reuse get_availability, resources, choices, validate. Staff trial, learner booking and replacement call allocate(db,context,start,exclude_lesson_id=None,preferences=None) → {starts_at,ends_at,instructor_id,vehicle_id}. Filter learner conflicts, course type, qualification, break, leave, shift, actual fleet status and overlaps. Rank eligible pairs by preference, continuity, lower day load and stable IDs. Never silently change time. No candidate → 409 with alternatives. Test adjacent windows, deterministic tie and last-slot race.

### C2 · M1 trial and assessment

Staff POST /v1/enquiries/{id}/trial {starts_at,date_of_birth,pickup_address} with a unique `Idempotency-Key` header per attempt → {lesson_id,learner_id}. CRM locks the enquiry, links an eligible prospect, schedules a trial without enrollment and sets trial_scheduled together. Replaying the same open attempt returns the same lesson; retries after cancellation or no-show use a new key. Staff cancellation and assigned instructor POST /lessons/{id}/no-show preserve the old lesson and reopen the enquiry as contacted. Assigned instructor POST /lessons/{id}/complete {ratings,remarks} advances the enquiry to trial_done. Trials create no credit or charge. Lock lesson and recheck start/status. Store compatible 1–5 ratings; duplicate outcomes do not add ratings. Test wrong teacher, cancellation, no-show, retry and rollback.

### C3 · M1 calls M2 on conversion

POST /v1/enquiries/{id}/convert delegates to M2 `activate_and_enroll` after locking the enquiry. The CRM service owns the outer transaction and changes enquiry status to converted in the same commit as enrollment, invoice, licensing handoff and the unique conversion receipt. The receipt is keyed by enquiry and preserves original enrollment, invoice, licence application and activation-state values, so retries return the same handoff identifiers after later enrollments or account activation. Require a completed linked trial and confirmed profile email; never link by unverified email. Missing contact → 422. Invalid transition or conflict → 409. M2 POST /v1/auth/activate {token,password} consumes one short-lived invitation atomically. Never return passwords or parent tokens in operational lists. Older conversions without receipts need reconciliation before replay.

### C4 · M1 books, M2 prices

POST /v1/lessons {enrollment_id,starts_at} plus Idempotency-Key → assigned lesson. Keep optional explicit resources for compatible callers. M1 book_lesson, cancel_lesson and reschedule_lesson call M2 credit_snapshot(db,actor,enrollment_id,lock=False) → {consumed,booked,remaining,kind,price}. Lock active enrollment before choosing course/extra/refresher. Derive usage from lessons, no second counter. Require confirmation for chargeable bookings. After flush use existing add_lesson_charge(db,enrollment_row,lesson) or void_lesson_charge on cancellation at least 180 minutes early. Never double insert invoice items. M2 record_payment(db,invoice_id,body,key,actor) → receipt including balance_due. Lock invoice, validate positive amount and ownership. Test concurrent last credit, duplicate payment, overpayment, charge failure and 179/180/181 minutes.

### C5 · M2 fleet and M1 reassignment

M1 calls M2 get_vehicle(db,id,lock=True) and find_free_vehicles(db,vehicle_type,start,end,exclude_lesson_id=None) → eligible vehicles. M2 PATCH /v1/vehicles/{id}/status {status} records event and calls M1 reassign(db,resource_type,resource_id,start,end,event_id) → {reassigned,needs_attention}. M1 add_absence uses the same command. The implementation locks affected future lessons, rechecks them through the shared allocator, excludes the original lesson and failed resource, and leaves unresolved lessons flagged for staff. Completed lesson history stays unchanged. Reassignment notifications join the triggering transaction.

### C6 · M2 reads M1 outcomes

Existing GET /v1/learners/{id}/progress delegates to M2 get_progress(db,actor,learner_id) → [{skill_id,name,rating,trend,remarks,date}]. M1 writes lesson_skill_ratings in C2. Lesson views selected under existing role and assignment scopes include instructor and vehicle labels. Completion and no-show events are deduplicated and inserted in the lesson transaction. Order progress by lesson time then ID. Scope learner to self and instructor to assigned learners. M2 assistant and learner portal reuse these reads. Game session owner only. Test first and second score, unrelated ID, reassignment and outcome-event rollback.

### C7 · M2 event delivery

M1 and M2 call notify(db,event_id,recipient_user_id,kind,entity_id) → {notification_id}. Resolve recipients from committed-intent relationships. Insert inside the originating transaction with unique event-recipient key. Deliver externally only after commit and separate approval. Proposed GET /v1/notifications → own rows only. Test rollback, retry and no cross-user reads.

### C8 · M2 compliance and reporting

Proposed staff/owner POST /v1/licences/{id}/attempts {starts_at} → schedule_test(db,actor,application_id,start,key) → {attempt_id,vehicle_id,result}. Check issue +30 days and six-month validity, lock application, prefer most_used_vehicle_id and use C5 plus a real reservation. Result pending → passed or failed once. Failed attempt permits a new eligible attempt. Test duplicate reservations and date boundaries. Proposed GET /v1/reports/summary?from=…&to=… → summary(db,actor,start,end) → {collections,dues,hours,compensation,costs,conversion,pass_rate}. Owner only, provide staff a separate limited operational projection. Count unique payments once, exclude voided business, reconcile completed hours and handle empty periods.
