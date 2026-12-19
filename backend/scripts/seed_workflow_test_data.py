"""Insert-only synthetic workflow seed. Defaults to a read-only dry run.

The seed creates records through application services where they own business
rules. It never edits reference courses, vehicles, existing account passwords,
or existing non-FG test records. Shared databases require an explicit later
approval before ``--apply`` may be used.
"""
from __future__ import annotations

import argparse
import os
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.engine import make_url

import app.models  # noqa: F401 - register the complete ORM before sessions
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.modules.auth.models import User
from app.modules.crm.models import Course, Enquiry
from app.modules.enrollment.models import Enrollment
from app.modules.enrollment.service import enroll
from app.modules.billing.models import Invoice, InvoiceItem, Payment
from app.modules.billing.service import create_course_invoice
from app.modules.fleet.models import Vehicle
from app.modules.instructors.models import Instructor, InstructorAbsence
from app.modules.instructors.service import LOCAL
from app.modules.learners.models import Learner
from app.modules.licensing.models import LicenceApplication, LicenceTestAttempt
from app.modules.scheduling import service as scheduling
from app.modules.scheduling.models import Lesson, LessonSkillRating, Skill

PREFIXES = ("FG_OPS_TEST", "FG_LEARNER_TEST", "FG_UI_TEST", "FG_DEMO")
ACCOUNT_SPECS = [("owner", "owner@demo.test"), ("staff", "staff@demo.test"),
                 ("staff", "staff02@demo.test")]
ACCOUNT_SPECS += [("instructor", "instructor@demo.test"),
                  *(("instructor", f"instructor{i:02d}@demo.test") for i in range(2, 5))]
ACCOUNT_SPECS += [("learner", "learner@demo.test"),
                  *(("learner", f"learner{i:02d}@demo.test") for i in range(2, 9))]
PASSWORD = "preview123"
LEARNER_COUNT, ENQUIRY_COUNT, TRIAL_COUNT = 8, 12, 6
REGULAR_LESSON_COUNT, COMPLETED_COUNT = 20, 15


def _learner_name(i: int) -> str:
    return f"{PREFIXES[(i - 1) // 2]}_LEARNER_{i:02d}"


def _enquiry_name(i: int) -> str:
    return f"{PREFIXES[(i - 1) // 3]}_ENQUIRY_{i:02d}"


def _test_phone(i: int) -> str:
    return f"900{7100000 + i:07d}"


def _course_list(db):
    return list(db.scalars(select(Course).where(Course.is_active.is_(True)).order_by(Course.id)))


def plan(db):
    if settings.app_env.strip().lower() in {"production", "prod"}:
        raise RuntimeError("Refusing to seed a production environment")
    emails = [email for _, email in ACCOUNT_SPECS]
    users = {u.email: u for u in db.scalars(select(User).where(User.email.in_(emails)))}
    courses = _course_list(db)
    if not courses:
        raise RuntimeError("No active courses exist; the seed will not create or change course configuration")
    car_courses = [c for c in courses if c.vehicle_type == "car"]
    course = next((c for c in car_courses if not c.is_per_lesson), None) or next(
        (c for c in courses if not c.is_per_lesson), courses[0])
    licensing_course = next((c for c in car_courses if c.includes_licence), None)
    missing_roles = [(role, email) for role, email in ACCOUNT_SPECS if email not in users]
    conflicts = [email for role, email in ACCOUNT_SPECS if email in users and
                 (users[email].role != role or not users[email].is_active or users[email].deleted_at)]
    instructor_specs = [e for r, e in ACCOUNT_SPECS if r == "instructor"]
    instructor_profiles = {}
    for email in instructor_specs:
        user = users.get(email)
        profile = db.scalar(select(Instructor).where(Instructor.user_id == user.id)) if user else None
        instructor_profiles[email] = profile
        if user and not profile:
            conflicts.append(f"{email} (existing account lacks instructor profile)")
        if profile and (not profile.is_active or profile.deleted_at or not profile.can_teach_car):
            conflicts.append(f"{email} (existing instructor profile is inactive or unqualified for the selected course)")

    learner_emails = [e for r, e in ACCOUNT_SPECS if r == "learner"]
    learner_records = {}
    for i, email in enumerate(learner_emails, 1):
        user = users.get(email)
        profile = db.scalar(select(Learner).where(Learner.user_id == user.id)) if user else None
        by_email = db.scalar(select(Learner).where(Learner.email == email))
        name = _learner_name(i)
        by_name = db.scalar(select(Learner).where(Learner.full_name == name))
        if user and profile and profile.full_name != name:
            conflicts.append(f"{email} (existing learner profile is not this synthetic record)")
        if any(row and (row.email != email or row.phone != _test_phone(i)) for row in (by_email, by_name)):
            conflicts.append(f"{email} (synthetic learner identity collision)")
        if user and (profile or by_name or by_email) and (profile or by_name or by_email).user_id != user.id:
            conflicts.append(f"{email} (synthetic learner profile is not linked to this account)")
        learner_records[email] = profile or by_name or by_email

    enquiry_records = { _enquiry_name(i): db.scalar(select(Enquiry).where(
        Enquiry.full_name == _enquiry_name(i))) for i in range(1, ENQUIRY_COUNT + 1) }
    prospects = {i: db.scalar(select(Learner).where(Learner.full_name == f"FG_TRIAL_PROSPECT_{i:02d}"))
                 for i in range(1, TRIAL_COUNT + 1)}
    if any(p and (p.phone != f"900{7200000+i:07d}" or p.status != "prospect" or p.user_id is not None)
           for i, p in prospects.items()):
        conflicts.append("trial prospect identity collision")
    expected_phones = {_test_phone(i): _learner_name(i) for i in range(1, LEARNER_COUNT + 1)}
    expected_phones.update({f"900{7200000+i:07d}": f"FG_TRIAL_PROSPECT_{i:02d}"
                            for i in range(1, TRIAL_COUNT + 1)})
    phone_rows = db.scalars(select(Learner).where(Learner.phone.in_(list(expected_phones))))
    for row in phone_rows:
        if row.full_name != expected_phones[row.phone]:
            conflicts.append(f"learner phone {row.phone} is already used by a non-seed record")
    for i in range(1, TRIAL_COUNT + 1):
        enquiry = enquiry_records.get(_enquiry_name(i))
        prospect = prospects.get(i)
        if enquiry and (enquiry.status != "trial_scheduled" or not enquiry.learner_id or
                        (prospect and enquiry.learner_id != prospect.id)):
            conflicts.append(f"{_enquiry_name(i)} (trial enquiry does not match the expected prospect workflow)")

    expected_keys = [f"fg-seed-course-{i:02d}" for i in range(1, REGULAR_LESSON_COUNT + 1)] + [
        f"fg-seed-trial-{i:02d}" for i in range(1, TRIAL_COUNT + 1)]
    existing_lessons = {row.idempotency_key: row for row in db.scalars(
        select(Lesson).where(Lesson.idempotency_key.in_(expected_keys)))}
    for key, row in existing_lessons.items():
        expected_type = "trial" if key.startswith("fg-seed-trial-") else "course"
        if row.lesson_type != expected_type:
            conflicts.append(f"{key} (idempotency key belongs to a different lesson type)")
    current = {
        "users": db.query(User).filter(User.email.in_(emails)).count(),
        "instructors": db.query(Instructor).count(), "learners": db.query(Learner).count(),
        "enrollments": db.query(Enrollment).count(), "enquiries": db.query(Enquiry).count(),
        "vehicles": db.query(Vehicle).count(), "lessons": db.query(Lesson).count(),
        "instructor_absences": db.query(InstructorAbsence).count(), "invoices": db.query(Invoice).count(),
        "invoice_items": db.query(InvoiceItem).count(),
        "payments": db.query(Payment).count(), "lesson_skill_ratings": db.query(LessonSkillRating).count(),
        "licence_applications": db.query(LicenceApplication).count(),
        "licence_test_attempts": db.query(LicenceTestAttempt).count(), "skills": db.query(Skill).count(),
    }
    active_vehicles = list(db.scalars(select(Vehicle).where(Vehicle.status == "active",
                                                             Vehicle.deleted_at.is_(None))))
    skills = list(db.scalars(select(Skill).where(Skill.vehicle_type == course.vehicle_type).order_by(Skill.sort_order, Skill.id)))
    existing_absences = list(db.scalars(select(InstructorAbsence).where(
        InstructorAbsence.reason.like("FG seed absence %"))))
    existing_payments = list(db.scalars(select(Payment).where(
        Payment.idempotency_key.like("fg-seed-payment-%"))))
    invoice_enrollments = set(db.scalars(select(Invoice.enrollment_id).where(Invoice.status != "void")))
    applications = list(db.scalars(select(LicenceApplication)))
    return {"users": users, "courses": courses, "course": course,
            "licensing_course": licensing_course, "missing_roles": missing_roles,
            "conflicts": sorted(set(conflicts)), "instructor_specs": instructor_specs,
            "instructor_profiles": instructor_profiles, "learner_emails": learner_emails,
            "learner_records": learner_records, "enquiry_records": enquiry_records,
            "prospects": prospects, "existing_lessons": existing_lessons,
            "active_vehicles": active_vehicles, "skills": skills,
            "existing_absences": existing_absences, "existing_payments": existing_payments,
            "invoice_enrollments": invoice_enrollments, "applications": applications,
            "current": current}


def _counts(p):
    new_profiles = sum(p["instructor_profiles"][e] is None for e in p["instructor_specs"])
    new_learners = sum(p["learner_records"][e] is None for e in p["learner_emails"])
    new_enquiries = sum(row is None for row in p["enquiry_records"].values())
    new_prospects = sum(x is None for x in p["prospects"].values())
    new_lessons = REGULAR_LESSON_COUNT + TRIAL_COUNT - len(p["existing_lessons"])
    new_absences = max(0, 2 - len(p["existing_absences"]))
    new_payments = max(0, 5 - len(p["existing_payments"]))
    planned_enrollments = 0
    planned_invoices = 0
    planned_base_invoices = 0
    planned_apps = 0
    for email in p["learner_emails"]:
        learner = p["learner_records"][email]
        if learner is None:
            planned_enrollments += 1
            planned_base_invoices += int(not p["course"].is_per_lesson)
            planned_invoices += int(not p["course"].is_per_lesson)
        else:
            enrollment = None
            for row in learner.enrollments:
                if row.course_id == p["course"].id and row.status == "active": enrollment = row
            if enrollment is None:
                planned_enrollments += 1
                planned_base_invoices += int(not p["course"].is_per_lesson)
                planned_invoices += int(not p["course"].is_per_lesson)
            elif enrollment.id not in p["invoice_enrollments"]:
                planned_base_invoices += 1
                planned_invoices += 1
    if p["licensing_course"]:
        for email in p["learner_emails"][:3]:
            learner = p["learner_records"][email]
            if learner is None:
                planned_enrollments += int(p["course"].id != p["licensing_course"].id)
                planned_invoices += int(p["course"].id != p["licensing_course"].id and not p["licensing_course"].is_per_lesson)
                planned_apps += 1
            else:
                existing = next((e for e in learner.enrollments if e.course_id == p["licensing_course"].id
                                 and e.status == "active"), None)
                if existing is None:
                    planned_enrollments += 1
                    planned_invoices += int(not p["licensing_course"].is_per_lesson)
                    planned_apps += 1
                elif not any(a.enrollment_id == existing.id for a in p["applications"]):
                    planned_apps += 1
    assessment_count = 0 if not p["skills"] else max(0, COMPLETED_COUNT - len(
        [row for row in p["existing_lessons"].values() if row.status == "completed"]))
    invoice_items = planned_base_invoices * int(not p["course"].is_per_lesson)
    if p["licensing_course"] and p["licensing_course"].id != p["course"].id:
        licensing_invoice_count = sum(1 for email in p["learner_emails"][:3]
            if p["learner_records"][email] is None or not any(
                e.course_id == p["licensing_course"].id and e.status == "active"
                for e in p["learner_records"][email].enrollments))
        invoice_items += licensing_invoice_count * int(not p["licensing_course"].is_per_lesson)
        planned_licence_invoices = licensing_invoice_count * int(not p["licensing_course"].is_per_lesson)
    else:
        planned_licence_invoices = 0
        fee = Decimal(os.getenv("FIRSTGEAR_GOVT_FEE_CAR_LICENCE", "0.00"))
        if fee > 0 and p["licensing_course"].includes_licence:
            invoice_items += planned_licence_invoices
    return {"users": len(p["missing_roles"]), "instructors": new_profiles,
            "learners": new_learners + new_prospects, "enrollments": planned_enrollments,
            "invoices": planned_invoices, "enquiries": new_enquiries,
            "invoice_items": invoice_items,
            "lessons": max(0, new_lessons), "lesson_skill_ratings": assessment_count,
            "instructor_absences": new_absences, "payments": new_payments,
            "licence_applications": planned_apps, "licence_test_attempts": 0,
            "courses": 0, "vehicles": 0, "skills": 0}


def _assert_local_target(db, allow_supabase=False):
    if settings.app_env.strip().lower() not in {"local", "test", "development"}:
        raise RuntimeError("Seed writes are restricted to local/test/development environments")
    bind = db.get_bind()
    target = make_url(str(getattr(bind, "engine", bind).url))
    if target.get_backend_name() == "sqlite" or target.host in {"localhost", "127.0.0.1", "::1"}:
        return
    configured = make_url(settings.database_url)
    is_supabase = bool(target.host and target.host.lower().endswith((".supabase.co", ".pooler.supabase.com")))
    if allow_supabase and is_supabase and configured.host == target.host:
        return
    if target.get_backend_name() != "sqlite" and target.host not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("Remote database writes are blocked")


def dry_report(p):
    print("DRY RUN: read-only planning; no rows written.")
    print(f"Existing active courses: {len(p['courses'])} (reference data will not be changed)")
    print(f"Selected enrollment course: id={p['course'].id} code={p['course'].code} type={p['course'].vehicle_type}")
    print("Licensing course:", f"id={p['licensing_course'].id} code={p['licensing_course'].code}" if p["licensing_course"] else "unavailable")
    print("Proposed account inserts:", ", ".join(f"{r}:{e}" for r,e in p["missing_roles"]) or "none")
    print("Account conflicts:", "; ".join(p["conflicts"]) or "none")
    print("Proposed synthetic inserts by table:")
    for table, count in _counts(p).items(): print(f"  {table}: {count}")
    print("Proposed data: 8 learner account/profile enrollments/invoices; 12 enquiries; 6 linked trial prospects and trial bookings; 20 regular lessons (15 historical completions plus 5 upcoming); 15 skill ratings when skills are installed; up to 5 partial payments; 2 absences exercising reassignment; up to 3 licence applications when an eligible reference course exists.")
    print("Reused/skipped: matching stable idempotency keys and synthetic identities; existing passwords, courses, and vehicles are untouched.")
    print("Counts before inserts:", p["current"])
    blockers = []
    if not any(v.vehicle_type == p["course"].vehicle_type for v in p["active_vehicles"]): blockers.append("no active vehicle matches selected course")
    if not p["skills"]: blockers.append(f"no {p['course'].vehicle_type} skills; assessments cannot be seeded")
    if not p["licensing_course"]: blockers.append("no active car course includes licence service; licensing applications cannot be seeded")
    if blockers: print("Blocked scenarios:", "; ".join(blockers))


def _get_or_create_user(db, email, role, created, existing):
    user = created.get(email) or existing.get(email)
    if user is None:
        user = User(full_name=f"FG_DEMO_{role.title()}_{email.split('@')[0]}", email=email,
                    password_hash=hash_password(PASSWORD), role=role)
        db.add(user); db.flush(); created[email] = user
    return user


def _accounts(db, p):
    if p["conflicts"]: raise RuntimeError("Synthetic identity conflicts: " + "; ".join(p["conflicts"]))
    if p["missing_roles"] and settings.app_env.strip().lower() not in {"local", "test", "development"}:
        raise RuntimeError("Creating demo logins is restricted to local/test/development")
    created = {}
    for role, email in p["missing_roles"]: _get_or_create_user(db, email, role, created, p["users"])
    instructor_users, profiles = [], []
    for n, email in enumerate(p["instructor_specs"]):
        user = _get_or_create_user(db, email, "instructor", created, p["users"])
        profile = p["instructor_profiles"][email] or db.scalar(select(Instructor).where(Instructor.user_id == user.id))
        if profile is None:
            profile = Instructor(user_id=user.id, gender="other", shift="both", can_teach_car=True,
                                 can_teach_scooter=True, hourly_rate=Decimal("250.00"))
            db.add(profile); db.flush()
        instructor_users.append(user); profiles.append(profile)
    return created, instructor_users, profiles


def _learners_enrollments_invoices(db, p, created, profiles):
    learners, enrollments, invoices = [], [], []
    for i, email in enumerate(p["learner_emails"], 1):
        user = _get_or_create_user(db, email, "learner", created, p["users"])
        learner = p["learner_records"][email]
        if learner is None:
            learner = Learner(full_name=_learner_name(i), phone=_test_phone(i), email=email,
                user_id=user.id, status="active", date_of_birth=date.today()-timedelta(days=25*365),
                address="Synthetic test address", guardian_name=f"FG Guardian {i}", guardian_phone=f"900{7300000+i:07d}")
            db.add(learner); db.flush()
        learners.append(learner)
        enrollment = db.scalar(select(Enrollment).where(Enrollment.learner_id == learner.id,
            Enrollment.course_id == p["course"].id, Enrollment.status == "active"))
        if enrollment is None:
            enrollment = enroll(db, learner.id, p["course"].id,
                primary_instructor_id=profiles[(i-1) % len(profiles)].id if profiles else None,
                commit=False, provision_account=False)
        enrollments.append(enrollment)
        invoice = db.scalar(select(Invoice).where(Invoice.enrollment_id == enrollment.id,
                                                  Invoice.status != "void"))
        if invoice is None: invoice = create_course_invoice(db, learner, enrollment, p["course"], commit=False)
        invoices.append(invoice)
    db.flush()
    return learners, enrollments, invoices


def _enquiries_and_trials(db, p, owner, learners, created):
    enquiry_rows = []
    for i in range(1, ENQUIRY_COUNT + 1):
        name = _enquiry_name(i)
        enquiry = p["enquiry_records"].get(name)
        if enquiry is None:
            trial_index = i if i <= TRIAL_COUNT else None
            prospect = p["prospects"].get(trial_index) if trial_index else None
            if trial_index and prospect is None:
                prospect = Learner(full_name=f"FG_TRIAL_PROSPECT_{trial_index:02d}",
                    phone=f"900{7200000+trial_index:07d}", email=f"trial{trial_index:02d}@demo.test",
                    status="prospect", date_of_birth=date.today()-timedelta(days=25*365),
                    pickup_address=f"Synthetic pickup point {trial_index}")
                db.add(prospect); db.flush()
            enquiry = Enquiry(full_name=name, phone=f"901{7400000+i:07d}", source=("call", "walk_in", "whatsapp")[(i-1)%3],
                course_id=p["course"].id, has_learner_licence=(i%2 == 0), preferred_time="morning",
                pickup_address=prospect.pickup_address if prospect else None, wants_trial=i <= TRIAL_COUNT,
                status="trial_scheduled" if i <= TRIAL_COUNT else "contacted",
                follow_up_on=date.today()+timedelta(days=1), learner_id=prospect.id if prospect else None,
                notes="Synthetic workflow test record")
            db.add(enquiry); db.flush()
        enquiry_rows.append(enquiry)
    db.flush()
    for i, enquiry in enumerate(enquiry_rows[:TRIAL_COUNT], 1):
        key = f"fg-seed-trial-{i:02d}"
        if db.scalar(select(Lesson.id).where(Lesson.idempotency_key == key)): continue
        prospect = db.get(Learner, enquiry.learner_id) if enquiry.learner_id else None
        if prospect is None: raise RuntimeError(f"Trial enquiry {enquiry.id} has no linked prospect")
        day = (datetime.now(LOCAL).date() + timedelta(days=35+i))
        start = datetime.combine(day, time(9 + (i%4), 0), LOCAL)
        context_course = db.get(Course, enquiry.course_id)
        scheduling.book_trial(db, owner, prospect, context_course, start, key, prospect.pickup_address)
    return enquiry_rows


def _historical_lessons(db, owner, instructor_users, profiles, learners, enrollments, p):
    """Make 15 completed examples through the completion service using a test clock."""
    skills = p["skills"]
    vehicle = next((v for v in p["active_vehicles"] if v.vehicle_type == p["course"].vehicle_type), None)
    if not vehicle or not skills:
        return []
    rows = []
    for i in range(1, COMPLETED_COUNT + 1):
        key = f"fg-seed-course-{i:02d}"
        existing = db.scalar(select(Lesson).where(Lesson.idempotency_key == key))
        if existing:
            rows.append(existing); continue
        n = (i-1) % len(learners)
        instructor = profiles[(i-1) % len(profiles)]
        user = instructor_users[(i-1) % len(instructor_users)]
        started = datetime.combine(datetime.now(LOCAL).date()-timedelta(days=i), time(9+(i%5), 0), LOCAL)
        row = Lesson(enrollment_id=enrollments[n].id, learner_id=learners[n].id,
            instructor_id=instructor.id, vehicle_id=vehicle.id, lesson_type="course",
            starts_at=started, ends_at=started+timedelta(minutes=p["course"].lesson_minutes),
            status="scheduled", created_by=owner.id, idempotency_key=key,
            instructor_remarks=f"Synthetic lesson {i}; completion recorded with seed clock")
        db.add(row); db.flush()
        skill = skills[(i-1) % len(skills)]
        scheduling.finish(db, user, row.id, SimpleNamespace(ratings={skill.id: (i%5)+1},
                          remarks=f"Synthetic skill assessment {i}"), now=row.ends_at+timedelta(minutes=1))
        rows.append(row)
    return rows


def _future_lessons(db, owner, learners, enrollments, p):
    from app.modules.scheduling.router import Booking
    rows = []
    for i in range(COMPLETED_COUNT+1, REGULAR_LESSON_COUNT+1):
        key = f"fg-seed-course-{i:02d}"
        existing = db.scalar(select(Lesson).where(Lesson.idempotency_key == key))
        if existing:
            rows.append(existing); continue
        n = (i-1) % len(learners)
        day = datetime.now(LOCAL).date()+timedelta(days=i)
        slots = scheduling.get_availability(db, owner, enrollments[n].id, day)
        if not slots: raise RuntimeError(f"No valid booking slot for synthetic lesson {i} on {day}")
        slot = slots[0]
        request = Booking(enrollment_id=enrollments[n].id, starts_at=slot["starts_at"],
                          instructor_id=slot["instructor_ids"][0], vehicle_id=slot["vehicle_ids"][0])
        rows.append(scheduling.book_lesson(db, owner, request, key))
    return rows


def _payments(db, owner, invoices):
    """Record five partial test payments without calling a service that commits internally."""
    for i, invoice in enumerate(invoices[:5], 1):
        key = f"fg-seed-payment-{i:02d}"
        if db.scalar(select(Payment.id).where(Payment.idempotency_key == key)): continue
        remaining = Decimal(invoice.total_amount) - Decimal(invoice.amount_paid)
        if remaining <= 0: continue
        amount = (remaining / Decimal("2")).quantize(Decimal("0.01"))
        if amount <= 0: continue
        payment = Payment(invoice_id=invoice.id, amount=amount, method=("upi", "card", "cash")[(i-1)%3],
                          reference_no=f"FG-SEED-{i:03d}", idempotency_key=key,
                          received_by=owner.id)
        db.add(payment); invoice.amount_paid = Decimal(invoice.amount_paid)+amount
        invoice.status = "paid" if invoice.amount_paid == invoice.total_amount else "partially_paid"
        db.flush()


def _absences(db, lessons):
    """Create two future absences on scheduled lessons, invoking reassignment."""
    scheduled_rows = [row for row in lessons if row.status == "scheduled"]
    existing = list(db.scalars(select(InstructorAbsence).where(InstructorAbsence.reason.like("FG seed absence %"))))
    for i, row in enumerate(scheduled_rows[:2], 1):
        reason = f"FG seed absence {i:02d}"
        if any(a.reason == reason for a in existing): continue
        outcome = scheduling.add_absence(db, row.instructor_id, row.starts_at, row.ends_at, reason)
        print(f"Absence scenario {i}: reassigned={outcome['reassigned']} needs_attention={outcome['needs_attention']}")


def _licensing(db, enrollments, p):
    if not p["licensing_course"]: return 0
    from app.modules.licensing.service import create_application
    eligible = []
    for enrollment in enrollments:
        if enrollment.course_id == p["licensing_course"].id:
            eligible.append(enrollment)
    # The eight primary enrollments use the selected course; create up to three
    # licence-service enrollments through the ordinary enrollment service.
    while len(eligible) < 3 and len(eligible) < len(enrollments):
        learner_idx = len(eligible)
        learner = db.get(Learner, enrollments[learner_idx].learner_id)
        match = db.scalar(select(Enrollment).where(Enrollment.learner_id == learner.id,
            Enrollment.course_id == p["licensing_course"].id, Enrollment.status == "active"))
        if not match:
            from app.modules.enrollment.service import enroll
            match = enroll(db, learner.id, p["licensing_course"].id,
                primary_instructor_id=enrollments[learner_idx].primary_instructor_id, commit=False,
                provision_account=False)
            create_course_invoice(db, learner, match, p["licensing_course"], commit=False)
        eligible.append(match)
    for enrollment in eligible[:3]:
        row = create_application(db, enrollment)
        if row.stage == "docs_pending":
            row.stage = "docs_collected"
    db.flush()
    return len(eligible[:3])


def seed(db, p, allow_supabase=False):
    _assert_local_target(db, allow_supabase=allow_supabase)
    if p["conflicts"]: raise RuntimeError("Synthetic identity conflicts: " + "; ".join(p["conflicts"]))
    created, instructor_users, profiles = _accounts(db, p)
    owner = _get_or_create_user(db, "owner@demo.test", "owner", created, p["users"])
    learners, enrollments, invoices = _learners_enrollments_invoices(db, p, created, profiles)
    enquiries = _enquiries_and_trials(db, p, owner, learners, created)
    completed = _historical_lessons(db, owner, instructor_users, profiles, learners, enrollments, p)
    upcoming = _future_lessons(db, owner, learners, enrollments, p)
    all_lessons = completed + upcoming
    _payments(db, owner, invoices)
    _absences(db, upcoming)
    licence_count = _licensing(db, enrollments, p)
    db.flush()
    return {"users": len(created), "learners": len(learners), "enquiries": len(enquiries),
            "completed_lessons": len(completed), "upcoming_lessons": len(upcoming),
            "trials": TRIAL_COUNT, "payments": min(5, len(invoices)), "licence_applications": licence_count}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="read-only plan (default)")
    parser.add_argument("--apply", action="store_true", help="apply inserts transactionally; requires local/test environment")
    parser.add_argument("--apply-supabase", action="store_true", help="apply reviewed synthetic inserts to the configured Supabase project")
    args = parser.parse_args()
    if (args.apply or args.apply_supabase) and args.dry_run: parser.error("choose dry-run or one apply mode")
    if args.apply and args.apply_supabase: parser.error("choose only one apply mode")
    with SessionLocal() as db:
        proposal = plan(db)
        dry_report(proposal)
        if not (args.apply or args.apply_supabase): return
        if args.apply:
            configured_target = make_url(settings.database_url)
            if configured_target.get_backend_name() != "sqlite" and configured_target.host not in {"localhost", "127.0.0.1", "::1"}:
                raise RuntimeError("--apply is restricted to local databases; remote database writes are blocked")
            _assert_local_target(db)
        if args.apply_supabase:
            configured_target = make_url(settings.database_url)
            host = (configured_target.host or "").lower()
            if not host.endswith((".supabase.co", ".pooler.supabase.com")):
                raise RuntimeError("--apply-supabase requires the configured Supabase PostgreSQL host")
            if proposal["conflicts"]:
                raise RuntimeError("Supabase seed blocked by identity conflicts: " + "; ".join(proposal["conflicts"]))
            if not proposal["skills"] or not proposal["licensing_course"] or not proposal["active_vehicles"]:
                raise RuntimeError("Supabase seed blocked because required vehicles, skills, or licensing course are unavailable")
        try:
            result = seed(db, proposal, allow_supabase=args.apply_supabase)
            db.commit()
            print("Seed transaction committed:", result)
        except Exception:
            db.rollback()
            raise


if __name__ == "__main__": main()
