"""Insert-only synthetic workflow seed. Defaults to a read-only dry run.

The seed creates records through application services where they own business
rules. It never edits reference courses, vehicles, existing account passwords,
or existing non-FG test records. Shared databases require an explicit later
approval before ``--apply`` may be used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
import re
from types import SimpleNamespace

from sqlalchemy import select, text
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
LEARNER_COUNT, ENQUIRY_COUNT, TRIAL_COUNT = 8, 12, 6
REGULAR_LESSON_COUNT, COMPLETED_COUNT = 20, 15
COMPLETED_TRIAL_COUNT = 2
PLAN_VERSION = 1


def demo_password():
    """Return an explicitly configured password; never silently seed a shared default."""
    password = os.getenv("FIRSTGEAR_DEMO_PASSWORD", "")
    if len(password.encode("utf-8")) < 12 or len(password.encode("utf-8")) > 72:
        raise RuntimeError("Set FIRSTGEAR_DEMO_PASSWORD to 12–72 UTF-8 bytes before creating demo accounts")
    return password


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
        if enquiry and (enquiry.status not in {"trial_scheduled", "trial_done", "converted"} or not enquiry.learner_id or
                        (prospect and enquiry.learner_id != prospect.id)):
            conflicts.append(f"{_enquiry_name(i)} (trial enquiry does not match the expected prospect workflow)")

    expected_keys = [f"fg-seed-course-{i:02d}" for i in range(1, REGULAR_LESSON_COUNT + 1)] + [
        f"trial-enquiry-{enquiry_records[_enquiry_name(i)].id}" for i in range(1, TRIAL_COUNT + 1)
        if enquiry_records[_enquiry_name(i)] is not None]
    existing_lessons = {row.idempotency_key: row for row in db.scalars(
        select(Lesson).where(Lesson.idempotency_key.in_(expected_keys)))}
    for key, row in existing_lessons.items():
        expected_type = "trial" if key.startswith("trial-enquiry-") else "course"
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
    existing_payment_keys = {row.idempotency_key for row in existing_payments}
    primary_invoice_new = {}
    return {"users": users, "courses": courses, "course": course,
            "licensing_course": licensing_course, "missing_roles": missing_roles,
            "conflicts": sorted(set(conflicts)), "instructor_specs": instructor_specs,
            "instructor_profiles": instructor_profiles, "learner_emails": learner_emails,
            "learner_records": learner_records, "enquiry_records": enquiry_records,
            "prospects": prospects, "existing_lessons": existing_lessons,
            "active_vehicles": active_vehicles, "skills": skills,
            "existing_absences": existing_absences, "existing_payments": existing_payments,
            "existing_payment_keys": existing_payment_keys,
            "primary_invoice_new": primary_invoice_new,
            "invoice_enrollments": invoice_enrollments, "applications": applications,
            "current": current}


def _counts(p):
    new_profiles = sum(p["instructor_profiles"][e] is None for e in p["instructor_specs"])
    new_learners = sum(p["learner_records"][e] is None for e in p["learner_emails"])
    new_enquiries = sum(row is None for row in p["enquiry_records"].values())
    new_prospects = sum(x is None for x in p["prospects"].values())
    new_lessons = REGULAR_LESSON_COUNT + TRIAL_COUNT - len(p["existing_lessons"])
    new_absences = max(0, 2 - len(p["existing_absences"]))
    new_payments = 0
    planned_enrollments = 0
    planned_invoices = 0
    planned_base_invoices = 0
    planned_apps = 0
    for email in p["learner_emails"]:
        learner = p["learner_records"][email]
        if learner is None:
            p["primary_invoice_new"][email] = not p["course"].is_per_lesson
            planned_enrollments += 1
            planned_base_invoices += int(not p["course"].is_per_lesson)
            planned_invoices += int(not p["course"].is_per_lesson)
        else:
            enrollment = None
            for row in learner.enrollments:
                if row.course_id == p["course"].id and row.status == "active": enrollment = row
            if enrollment is None:
                p["primary_invoice_new"][email] = not p["course"].is_per_lesson
                planned_enrollments += 1
                planned_base_invoices += int(not p["course"].is_per_lesson)
                planned_invoices += int(not p["course"].is_per_lesson)
            elif enrollment.id not in p["invoice_enrollments"]:
                p["primary_invoice_new"][email] = True
                planned_base_invoices += 1
                planned_invoices += 1
            else:
                p["primary_invoice_new"][email] = False
    new_payments = sum(1 for index, email in enumerate(p["learner_emails"][:5], 1)
                       if p["primary_invoice_new"].get(email, False)
                       and f"fg-seed-payment-{index:02d}" not in p["existing_payment_keys"])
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
    assessment_count = 0 if not p["skills"] else max(
        0, COMPLETED_COUNT + COMPLETED_TRIAL_COUNT - sum(
            row.status == "completed" for row in p["existing_lessons"].values()))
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
            "lessons": max(0, new_lessons) + min(1, planned_apps), "lesson_skill_ratings": assessment_count,
            "instructor_absences": new_absences, "payments": new_payments,
            "licence_applications": planned_apps, "licence_test_attempts": min(1, planned_apps),
            "courses": 0, "vehicles": 0, "skills": 0}


def _assert_local_target(db, allow_supabase=False):
    if settings.app_env.strip().lower() not in {"local", "test", "development"}:
        raise RuntimeError("Seed writes are restricted to local/test/development environments")
    bind = db.get_bind()
    target = make_url(str(getattr(bind, "engine", bind).url))
    if target.get_backend_name() == "sqlite" or target.host in {"localhost", "127.0.0.1", "::1"}:
        return
    configured = make_url(settings.database_url)
    is_supabase = bool(target.host and re.fullmatch(r"db\.([a-z0-9]{20})\.supabase\.co", target.host.lower()))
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
    print("Proposed data: 8 learner account/profile enrollments/invoices; 12 enquiries; 6 linked trial prospects and bookings (2 completed, 4 upcoming); 20 regular lessons (15 completed, 5 upcoming); 17 skill ratings when skills are installed; up to 5 partial payments; up to 2 absences exercising reassignment; up to 3 licence applications and 1 pending driving test when reference data permits.")
    print("Reused/skipped: matching stable idempotency keys and synthetic identities; existing passwords, courses, and vehicles are untouched.")
    print("Counts before inserts:", p["current"])
    blockers = []
    if not any(v.vehicle_type == p["course"].vehicle_type for v in p["active_vehicles"]): blockers.append("no active vehicle matches selected course")
    if not p["skills"]: blockers.append(f"no {p['course'].vehicle_type} skills; assessments cannot be seeded")
    if not p["licensing_course"]: blockers.append("no active car course includes licence service; licensing applications cannot be seeded")
    if blockers: print("Blocked scenarios:", "; ".join(blockers))


def _seed_blockers(p):
    blockers = []
    if p["conflicts"]:
        blockers.extend(p["conflicts"])
    if not any(v.vehicle_type == p["course"].vehicle_type for v in p["active_vehicles"]):
        blockers.append("no active vehicle matches the selected course")
    if not p["skills"]:
        blockers.append(f"no {p['course'].vehicle_type} skills are installed")
    if len(p["instructor_specs"]) < 2:
        blockers.append("at least two synthetic instructor accounts are required")
    return blockers


def _supabase_identity(db, expected_project_ref=None):
    configured = make_url(settings.database_url)
    bind = db.get_bind()
    target = make_url(str(getattr(bind, "engine", bind).url))
    match = re.fullmatch(r"db\.([a-z0-9]{20})\.supabase\.co", (target.host or "").lower())
    if target.get_backend_name() != "postgresql" or not match:
        raise RuntimeError("Remote seed requires a direct db.<project-ref>.supabase.co PostgreSQL connection")
    project_ref = match.group(1)
    if configured.host != target.host or configured.port != target.port or configured.database != target.database:
        raise RuntimeError("Configured and active database connections do not identify the same target")
    if expected_project_ref != project_ref:
        raise RuntimeError("Connected Supabase project does not match --expected-project-ref")
    database, schema = db.execute(text("SELECT current_database(), current_schema()")).one()
    if database != "postgres" or schema != "public" or target.database != "postgres":
        raise RuntimeError("Remote seed is restricted to the verified Supabase postgres/public target")
    return {"project_ref": project_ref, "database": database, "schema": schema}


def _review_payload(p, identity):
    course = p["course"]
    licensing_course = p["licensing_course"]
    return {
        "version": PLAN_VERSION,
        "target": identity,
        "course": {"id": course.id, "code": course.code, "vehicle_type": course.vehicle_type,
                   "lesson_count": course.lesson_count, "lesson_minutes": course.lesson_minutes,
                   "price": str(course.price), "includes_licence": bool(course.includes_licence)},
        "licensing_course": ({"id": licensing_course.id, "code": licensing_course.code}
                             if licensing_course else None),
        "accounts_to_create": [list(item) for item in p["missing_roles"]],
        "counts": _counts(p),
        "existing_counts": p["current"],
        "conflicts": p["conflicts"],
        "blocked_scenarios": _seed_blockers(p),
        "insert_only_contract": {
            "existing_passwords_reset": False,
            "courses_or_vehicles_updated": False,
            "existing_business_rows_updated": False,
            "execution_transaction": True,
        },
    }


def _review_digest(payload):
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def write_review_plan(path, p, identity):
    payload = _review_payload(p, identity)
    receipt = {"dry_run_succeeded": not _seed_blockers(p), "sha256": _review_digest(payload),
               "plan": payload}
    Path(path).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Reviewed-plan candidate written (synthetic data only); SHA-256: {receipt['sha256']}")
    if not receipt["dry_run_succeeded"]:
        print("This plan is not eligible for apply until blockers are resolved and a clean dry run is produced.")
    return receipt


def verify_supabase_approval(p, identity, *, authorized, expected_project_ref,
                             reviewed_plan, reviewed_sha256, approval_value=None):
    if not authorized or approval_value != "I_APPROVE_INSERT_ONLY":
        raise RuntimeError("Remote writes require --authorize-supabase-seed and FIRSTGEAR_ALLOW_SUPABASE_SEED=I_APPROVE_INSERT_ONLY")
    if expected_project_ref != identity["project_ref"]:
        raise RuntimeError("Expected Supabase project identity does not match the connected database")
    if not reviewed_plan or not reviewed_sha256:
        raise RuntimeError("Remote writes require a reviewed plan file and its SHA-256")
    try:
        receipt = json.loads(Path(reviewed_plan).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("The reviewed dry-run plan cannot be read") from exc
    payload = _review_payload(p, identity)
    digest = _review_digest(payload)
    if not receipt.get("dry_run_succeeded") or receipt.get("plan") != payload:
        raise RuntimeError("A successful dry run for the current database state is required")
    if receipt.get("sha256") != digest or reviewed_sha256.lower() != digest:
        raise RuntimeError("Reviewed plan hash mismatch; review a fresh dry run before any write")
    if _seed_blockers(p):
        raise RuntimeError("Remote seed is blocked: " + "; ".join(_seed_blockers(p)))
    return digest


def _get_or_create_user(db, email, role, created, existing):
    user = created.get(email) or existing.get(email)
    if user is None:
        user = User(full_name=f"FG_DEMO_{role.title()}_{email.split('@')[0]}", email=email,
                    password_hash=hash_password(demo_password()), role=role)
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
            profile = Instructor(user_id=user.id, gender="other", shift=("morning", "evening", "both", "both")[n % 4], can_teach_car=True,
                                 can_teach_scooter=True, hourly_rate=Decimal("250.00"))
            db.add(profile); db.flush()
        instructor_users.append(user); profiles.append(profile)
    return created, instructor_users, profiles


def _learners_enrollments_invoices(db, p, created, profiles):
    learners, enrollments, invoices, new_invoice_ids = [], [], [], set()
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
        if invoice is None:
            invoice = create_course_invoice(db, learner, enrollment, p["course"], commit=False)
            new_invoice_ids.add(invoice.id)
        invoices.append(invoice)
    db.flush()
    return learners, enrollments, invoices, new_invoice_ids


def _enquiries_and_trials(db, p, owner, instructor_users, profiles):
    enquiry_rows, new_enquiry_names = [], set()
    for i in range(1, ENQUIRY_COUNT + 1):
        name = _enquiry_name(i)
        enquiry = p["enquiry_records"].get(name)
        if enquiry is None:
            new_enquiry_names.add(name)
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
        key = f"trial-enquiry-{enquiry.id}"
        if db.scalar(select(Lesson.id).where(Lesson.idempotency_key == key)): continue
        prospect = db.get(Learner, enquiry.learner_id) if enquiry.learner_id else None
        if prospect is None: raise RuntimeError(f"Trial enquiry {enquiry.id} has no linked prospect")
        day = (datetime.now(LOCAL).date() + timedelta(days=35+i))
        start = datetime.combine(day, time(9 + (i%4), 0), LOCAL)
        context_course = db.get(Course, enquiry.course_id)
        trial = scheduling.book_trial(db, owner, prospect, context_course, start,
                                      f"trial-enquiry-{enquiry.id}", prospect.pickup_address)
        if i <= COMPLETED_TRIAL_COUNT and _enquiry_name(i) in new_enquiry_names:
            # Book through normal availability checks, then use the test clock to
            # finish this newly inserted synthetic row as a historical example.
            past_day = datetime.now(LOCAL).date() - timedelta(days=40 + i)
            trial.starts_at = datetime.combine(past_day, time(9 + i, 0), LOCAL)
            trial.ends_at = trial.starts_at + timedelta(minutes=min(context_course.lesson_minutes, 30))
            assigned = db.get(Instructor, trial.instructor_id)
            teacher = db.get(User, assigned.user_id)
            ratings = {p["skills"][0].id: 4} if p["skills"] else {}
            scheduling.finish(db, teacher, trial.id,
                              SimpleNamespace(ratings=ratings, remarks=f"Synthetic completed trial {i}"),
                              now=trial.ends_at + timedelta(minutes=1))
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


def _future_lessons(db, staff, learners, enrollments, p):
    from app.modules.scheduling.router import Booking
    rows, inserted = [], []
    for i in range(COMPLETED_COUNT+1, REGULAR_LESSON_COUNT+1):
        key = f"fg-seed-course-{i:02d}"
        existing = db.scalar(select(Lesson).where(Lesson.idempotency_key == key))
        if existing:
            rows.append(existing); continue
        n = (i-1) % len(learners)
        day = datetime.now(LOCAL).date()+timedelta(days=i)
        slots = scheduling.get_availability(db, staff, enrollments[n].id, day)
        if not slots: raise RuntimeError(f"No valid booking slot for synthetic lesson {i} on {day}")
        preferred_instructor = enrollments[n].primary_instructor_id
        slot = next((candidate for candidate in slots
                     if preferred_instructor in candidate["instructor_ids"]), slots[0])
        instructor_id = (preferred_instructor if preferred_instructor in slot["instructor_ids"]
                         else slot["instructor_ids"][0])
        request = Booking(enrollment_id=enrollments[n].id, starts_at=slot["starts_at"],
                          instructor_id=instructor_id, vehicle_id=slot["vehicle_ids"][0])
        row = scheduling.book_lesson(db, staff, request, key)
        rows.append(row)
        inserted.append(row)
    return rows, inserted


def _payments(db, owner, invoices, new_invoice_ids):
    """Record five partial test payments without calling a service that commits internally."""
    for i, invoice in enumerate(invoices[:5], 1):
        if invoice.id not in new_invoice_ids:
            continue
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
    staff = db.scalar(select(User).where(User.role == "staff").order_by(User.id))
    if staff is None:
        raise RuntimeError("A staff account is required to seed instructor absences")
    scheduled_rows = [row for row in lessons if row.status == "scheduled"]
    existing = list(db.scalars(select(InstructorAbsence).where(InstructorAbsence.reason.like("FG seed absence %"))))
    for i, row in enumerate(scheduled_rows[:2], 1):
        reason = f"FG seed absence {i:02d}"
        if any(a.reason == reason for a in existing): continue
        outcome = scheduling.add_absence(db, staff, row.instructor_id, row.starts_at, row.ends_at, reason)
        print(f"Absence scenario {i}: reassigned={outcome['reassigned']} needs_attention={outcome['needs_attention']}")


def _licensing(db, enrollments, p, staff):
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
    created_apps = []
    for enrollment in eligible[:3]:
        prior = db.scalar(select(LicenceApplication).where(
            LicenceApplication.enrollment_id == enrollment.id))
        row = create_application(db, enrollment)
        if prior is None:
            created_apps.append(row)
    # One synthetic licence journey reaches a pending DL test. Only newly
    # inserted applications are advanced; a rerun never changes old records.
    if created_apps and p["active_vehicles"]:
        from app.modules.licensing import service as licensing
        row = created_apps[0]
        issued = datetime.now(LOCAL).date() - timedelta(days=45)
        row.ll_number = f"FG-LL-DEMO-{row.id}"
        row.ll_issued_on = issued
        row.ll_expires_on = licensing.six_months(issued)
        row.stage = "ll_issued"
        enrollment = next(item for item in eligible if item.id == row.enrollment_id)
        for offset in range(45, 90):
            day = datetime.now(LOCAL).date() + timedelta(days=offset)
            slots = scheduling.get_availability(db, staff, enrollment.id, day)
            if slots:
                licensing.schedule_test(db, staff, row.id, slots[0]["starts_at"],
                                        f"fg-seed-dl-test-{row.id}")
                break
    db.flush()
    return len(created_apps)


def seed(db, p, allow_supabase=False):
    _assert_local_target(db, allow_supabase=allow_supabase)
    if p["conflicts"]: raise RuntimeError("Synthetic identity conflicts: " + "; ".join(p["conflicts"]))
    created, instructor_users, profiles = _accounts(db, p)
    owner = _get_or_create_user(db, "owner@demo.test", "owner", created, p["users"])
    staff = _get_or_create_user(db, "staff@demo.test", "staff", created, p["users"])
    learners, enrollments, invoices, new_invoice_ids = _learners_enrollments_invoices(db, p, created, profiles)
    enquiries = _enquiries_and_trials(db, p, owner, instructor_users, profiles)
    completed = _historical_lessons(db, owner, instructor_users, profiles, learners, enrollments, p)
    upcoming, inserted_upcoming = _future_lessons(db, staff, learners, enrollments, p)
    _payments(db, owner, invoices, new_invoice_ids)
    _absences(db, inserted_upcoming)
    licence_count = _licensing(db, enrollments, p, staff)
    db.flush()
    return {"users": len(created), "learners": len(learners), "enquiries": len(enquiries),
            "completed_lessons": len(completed), "upcoming_lessons": len(upcoming),
            "trials": TRIAL_COUNT, "payments": min(5, len(invoices)), "licence_applications": licence_count}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="read-only plan (default)")
    parser.add_argument("--apply", action="store_true", help="apply inserts transactionally; requires local/test environment")
    parser.add_argument("--apply-supabase", action="store_true", help="apply a reviewed insert-only plan to a verified Supabase project")
    parser.add_argument("--write-plan", metavar="PATH", help="write a synthetic-data-only review receipt during a successful Supabase dry run")
    parser.add_argument("--expected-project-ref", help="the exact 20-character Supabase project reference to verify")
    parser.add_argument("--reviewed-plan", metavar="PATH", help="successful dry-run receipt reviewed by a human")
    parser.add_argument("--reviewed-plan-sha256", help="digest printed by the dry run and reviewed plan")
    parser.add_argument("--authorize-supabase-seed", action="store_true", help="explicitly authorize the reviewed remote insert transaction")
    args = parser.parse_args()
    if (args.apply or args.apply_supabase) and args.dry_run: parser.error("choose dry-run or one apply mode")
    if args.apply and args.apply_supabase: parser.error("choose only one apply mode")
    if args.write_plan and not args.dry_run: parser.error("--write-plan is available only with --dry-run")
    if args.apply_supabase and not (args.expected_project_ref and args.reviewed_plan and
                                    args.reviewed_plan_sha256 and args.authorize_supabase_seed):
        parser.error("--apply-supabase requires --expected-project-ref, --reviewed-plan, --reviewed-plan-sha256, and --authorize-supabase-seed")
    if args.write_plan and not args.expected_project_ref:
        parser.error("a remote review plan requires --expected-project-ref")
    with SessionLocal() as db:
        proposal = plan(db)
        dry_report(proposal)
        if args.write_plan:
            identity = _supabase_identity(db, args.expected_project_ref)
            receipt = write_review_plan(args.write_plan, proposal, identity)
            if not receipt["dry_run_succeeded"]:
                raise RuntimeError("Dry-run has blockers; no eligible reviewed plan was produced")
        if not (args.apply or args.apply_supabase): return
        if args.apply:
            configured_target = make_url(settings.database_url)
            if configured_target.get_backend_name() != "sqlite" and configured_target.host not in {"localhost", "127.0.0.1", "::1"}:
                raise RuntimeError("--apply is restricted to local databases; remote database writes are blocked")
            _assert_local_target(db)
        if args.apply_supabase:
            identity = _supabase_identity(db, args.expected_project_ref)
            verify_supabase_approval(
                proposal, identity, authorized=args.authorize_supabase_seed,
                expected_project_ref=args.expected_project_ref, reviewed_plan=args.reviewed_plan,
                reviewed_sha256=args.reviewed_plan_sha256,
                approval_value=os.getenv("FIRSTGEAR_ALLOW_SUPABASE_SEED"))
        try:
            result = seed(db, proposal, allow_supabase=args.apply_supabase)
            db.commit()
            print("Seed transaction committed:", result)
        except Exception:
            db.rollback()
            raise


if __name__ == "__main__": main()
