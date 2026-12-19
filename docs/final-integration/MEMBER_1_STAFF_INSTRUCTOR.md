# MEMBER 1 STAFF INSTRUCTOR

Proposed handover · approval pending · 13 engineering hours before joint QA

Protect trial completion and conversion first. Then make both booking paths use one allocator. Keep today, no-show, assessment and absence APIs.

Paths relative to backend/app/modules unless a repository root is named. See [contracts](SHARED_CONTRACTS.md) for exact calls and [test cases](INTEGRATION_AND_TESTING.md) for sign-off. P0 blocks safe use of the affected flow, P1 closes core gaps, P2 follows the core rehearsal. No schema change unless stated here or in the linked contract. M3 makes no database changes.

## A01 · Trial completion can be asserted by staff

**P0 · 1 h · C2, C3**

crm/service.py update_enquiry accepts status writes. enquiries-page.tsx sends trial_done.

**Repair and acceptance**

Restrict patch to contact, follow-up and lost. Require the linked completed trial before conversion. Reject forged transitions with 409. Test wrong instructor and cancelled trials.

## A06 · Conversion has no account handoff

**P0 · 1.5 h · C3**

crm/service.py convert_enquiry coordinates enrollment and invoice directly. Retry relies on latest active enrollment.

**Repair and acceptance**

Delegate to C3. Store conversion result by enquiry, with unique reference in migration. Test rollback on invoice error and retry after another enrollment. Staff should receive stable IDs and activation state.

## A02 · Trial cancellation and retry stop at the enrollment check

**P1 · 1.5 h · C2**

scheduling/service.py scheduled, cancel_lesson and reschedule_lesson expect an enrollment. finish handles a trial separately.

**Repair and acceptance**

Reuse scheduled with trial context. Reopen enquiry for no-show or cancellation, retain original lesson, key new attempts separately. Test repeat cancel, retry and no credit or charge.

## A05 · Absence recovery covers instructors only

**P1 · 2 h · C5, C7**

scheduling/service.py add_absence assigns teachers or flags attention. No vehicle replacement entry point.

**Repair and acceptance**

Extract replacement under row locks. Preserve past feedback. Return reassigned and unresolved IDs, never assign unavailable resources. Test simultaneous absence and breakdown, no substitute, historical records and repeated event.

## A03 · No instructor-managed weekly availability

**P1 · 3 h · C1**

instructors/models.py Instructor.shift and InstructorAbsence cover fixed shifts and leave. instructors/router.py lacks self-service periods.

**Repair and acceptance**

Add own weekly windows, breaks and dated overrides with M2 migration. Intersect with school hours. Fall back to current shift. Reject overlap and editing another teacher. Test lunch, holiday, boundaries and booked slots.

## A04 · Regular booking requires manual resource IDs

**P1 · 3 h · C1, C4, C5**

scheduling/router.py Booking and scheduling/service.py book_trial, choices, validate, book_lesson and reschedule_lesson select resources differently.

**Repair and acceptance**

Extract one allocation function. Accept time with optional staff preferences. Route trial, regular, move and replacement through it. Keep constraint names. Test no eligible pair, ties, qualifications, old-slot exclusion, three simultaneous conflicts and replay.

## A07 · Lesson summaries lack display names and change signals

**P2 · 1 h · C6, C7**

scheduling/service.py view returns numeric IDs. finish stores ratings but publishes no event.

**Repair and acceptance**

Return minimal authorized resource labels. Emit completion and no-show events in transaction. Retain assigned-only completion, skill type and start checks. Test duplicate completion, reporting hours and progress visibility.
