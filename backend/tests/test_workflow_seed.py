"""Safety tests for insert-only workflow seed planning."""
from datetime import date, timedelta
import os
from app.modules.auth.models import User
from app.modules.crm.models import Course, Enquiry
from app.modules.billing.models import Invoice, InvoiceItem, Payment
from app.modules.enrollment.models import Enrollment
from app.modules.fleet.models import Vehicle
from app.modules.instructors.models import Instructor, InstructorAbsence
from app.modules.licensing.models import LicenceApplication, LicenceTestAttempt
from app.modules.learners.models import Learner
from app.modules.scheduling.models import Lesson, LessonSkillRating, Skill
from scripts import seed_workflow_test_data as seed


def test_plan_reuses_course_and_reports_only_missing_test_records(db, factory, monkeypatch, client, tmp_path):
    from app.core.config import settings
    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setenv("FIRSTGEAR_DEMO_PASSWORD", "FirstGear-Test-Seed-Password!")
    course = factory(Course, code="SAFE1", name="Car test", vehicle_type="car", price=5000,
                     is_per_lesson=False, lesson_count=10, lesson_minutes=45, simulator_sessions=0,
                     includes_licence=False, includes_pickup=False, extra_lesson_price=450,
                     gst_rate=18, min_age=18, is_active=True)
    factory(Course, code="SAFE2", name="Car licence test", vehicle_type="car", price=6500,
            is_per_lesson=False, lesson_count=10, lesson_minutes=45, simulator_sessions=0,
            includes_licence=True, includes_pickup=False, extra_lesson_price=450,
            gst_rate=18, min_age=18, is_active=True)
    existing_staff = factory(User, full_name="Existing Staff", email="staff@demo.test",
                             role="staff", password_hash="must-not-change")
    for i in range(4):
        user = factory(User, full_name=f"Instructor {i}", email=f"instructor{i}@fixture.test",
                        role="instructor", password_hash="unused")
        factory(Instructor, user_id=user.id, gender="other", shift="both", hourly_rate=250,
                can_teach_car=True, can_teach_scooter=True)
    factory(Vehicle, registration_no="SAFE001", display_name="Seed Car", vehicle_type="car",
            status="active", odometer_km=1000)
    skill = factory(Skill, code="SAFE_SKILL", name="Safe control", vehicle_type="car", sort_order=1)
    before_course = (course.name, course.price, course.lesson_count)
    proposal = seed.plan(db)
    assert len(proposal["courses"]) == 2
    assert proposal["conflicts"] == []
    assert len(proposal["missing_roles"]) == 14
    seed.seed(db, proposal)
    db.flush()
    first_counts = (db.query(Learner).count(), db.query(Enquiry).count(), db.query(Lesson).count(),
                    db.query(LessonSkillRating).count(), db.query(Invoice).count(), db.query(InvoiceItem).count(),
                    db.query(Payment).count(), db.query(InstructorAbsence).count(),
                    db.query(LicenceApplication).count())
    assert first_counts == (14, 12, 27, 17, 11, 11, 5, 2, 3)
    assert db.query(LicenceTestAttempt).count() == 1
    assert db.query(LicenceTestAttempt).one().result == "pending"
    assert db.query(Enquiry).filter(Enquiry.status == "trial_done").count() == 2
    assert db.query(Lesson).filter(Lesson.lesson_type == "trial", Lesson.status == "completed").count() == 2
    assert db.query(Lesson).filter(Lesson.lesson_type == "trial", Lesson.status == "scheduled").count() == 4
    assert db.query(Lesson).filter(Lesson.lesson_type == "test_day", Lesson.status == "scheduled").count() == 1
    assert existing_staff.password_hash == "must-not-change"
    assert {row.shift for row in db.query(Instructor).all()} == {"morning", "evening", "both"}
    from sqlalchemy import func
    assert {role: count for role, count in db.query(User.role, func.count()).group_by(User.role).all()} == {
        "owner": 1, "staff": 2, "instructor": 8, "learner": 8}
    assigned_demo_instructors = {email for (email,) in db.query(User.email).join(Instructor, User.id == Instructor.user_id)
        .join(Lesson, Lesson.instructor_id == Instructor.id)
        .filter(User.email.in_([f"instructor@demo.test"] +
                               [f"instructor{i:02d}@demo.test" for i in range(2, 5)])).distinct()}
    assert assigned_demo_instructors == {"instructor@demo.test", "instructor02@demo.test",
                                         "instructor03@demo.test", "instructor04@demo.test"}
    from app.modules.scheduling import service as scheduling
    owner = db.query(User).filter(User.role == "owner").first()
    enrollment = db.query(Enrollment).filter(Enrollment.learner_id == db.query(Learner.id).filter(
        Learner.email == "learner@demo.test").scalar_subquery()).first()
    availability = scheduling.get_availability(db, owner, enrollment.id,
                                                date.today() + timedelta(days=70))
    assert availability
    from app.modules.instructors.service import on_shift
    lesson_minutes = db.get(Course, enrollment.course_id).lesson_minutes
    for slot in availability:
        for instructor_id in slot["instructor_ids"]:
            teacher = db.get(Instructor, instructor_id)
            assert on_shift(teacher.shift, slot["starts_at"],
                            slot["starts_at"] + timedelta(minutes=lesson_minutes))
    before = (
        tuple((row.idempotency_key, row.status, row.instructor_id, row.starts_at, row.needs_attention)
              for row in db.query(Lesson).order_by(Lesson.id)),
        tuple((row.id, str(row.amount_paid), row.status) for row in db.query(Invoice).order_by(Invoice.id)),
        tuple((row.id, row.stage, row.ll_number, row.ll_issued_on) for row in db.query(LicenceApplication).order_by(LicenceApplication.id)),
    )
    after_first = seed.plan(db)
    seed.seed(db, after_first)
    db.flush()
    assert (db.query(Learner).count(), db.query(Enquiry).count(), db.query(Lesson).count(),
            db.query(LessonSkillRating).count(), db.query(Invoice).count(),
            db.query(InvoiceItem).count(), db.query(Payment).count(), db.query(InstructorAbsence).count(),
            db.query(LicenceApplication).count()) == first_counts
    after = (
        tuple((row.idempotency_key, row.status, row.instructor_id, row.starts_at, row.needs_attention)
              for row in db.query(Lesson).order_by(Lesson.id)),
        tuple((row.id, str(row.amount_paid), row.status) for row in db.query(Invoice).order_by(Invoice.id)),
        tuple((row.id, row.stage, row.ll_number, row.ll_issued_on) for row in db.query(LicenceApplication).order_by(LicenceApplication.id)),
    )
    assert after == before
    assert (course.name, course.price, course.lesson_count) == before_course
    response = client.post("/v1/auth/login", json={"email": "learner@demo.test",
                               "password": os.environ["FIRSTGEAR_DEMO_PASSWORD"]})
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_conflicting_role_account_aborts_without_password_change(db, factory, monkeypatch):
    from app.core.config import settings
    from app.modules.auth.models import User
    monkeypatch.setattr(settings, "app_env", "test")
    factory(Course, code="SAFE2", name="Car test", vehicle_type="car", price=5000,
            is_per_lesson=False, lesson_count=10, lesson_minutes=45, simulator_sessions=0,
            includes_licence=False, includes_pickup=False, extra_lesson_price=450,
            gst_rate=18, min_age=18, is_active=True)
    existing = factory(User, full_name="Conflict", email="owner@demo.test", role="staff",
                       password_hash="unchanged")
    plan = seed.plan(db)
    assert "owner@demo.test" in plan["conflicts"]
    try:
        seed.seed(db, plan)
    except RuntimeError:
        pass
    else:
        raise AssertionError("Expected conflict to abort")
    assert existing.password_hash == "unchanged"


def test_seed_rolls_back_all_partial_inserts(db, factory, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setenv("FIRSTGEAR_DEMO_PASSWORD", "FirstGear-Test-Seed-Password!")
    factory(Course, code="SAFE3", name="Car test", vehicle_type="car", price=5000,
            is_per_lesson=False, lesson_count=10, lesson_minutes=45, simulator_sessions=0,
            includes_licence=False, includes_pickup=False, extra_lesson_price=450,
            gst_rate=18, min_age=18, is_active=True)
    for i in range(4):
        user = factory(User, full_name=f"Rollback Instructor {i}", email=f"rollback{i}@fixture.test",
                       role="instructor", password_hash="unused")
        factory(Instructor, user_id=user.id, gender="other", shift="both", hourly_rate=250)
    factory(Vehicle, registration_no="SAFE003", display_name="Rollback Car", vehicle_type="car",
            status="active", odometer_km=1000)
    factory(Skill, code="ROLLBACK_SKILL", name="Safe control", vehicle_type="car", sort_order=1)
    proposal = seed.plan(db)
    original = seed._future_lessons
    monkeypatch.setattr(seed, "_future_lessons", lambda *args: (_ for _ in ()).throw(RuntimeError("injected failure")))
    try:
        seed.seed(db, proposal)
    except RuntimeError as exc:
        assert str(exc) == "injected failure"
        db.rollback()
    else:
        raise AssertionError("Expected injected failure")
    assert db.query(User).filter(User.email == "owner@demo.test").count() == 0
    assert db.query(Learner).count() == 0
    assert db.query(Enquiry).count() == 0
    assert db.query(Invoice).count() == 0
    assert db.query(Lesson).count() == 0


def test_apply_refuses_remote_database_target(db, factory, monkeypatch):
    import sys
    from app.core.config import settings
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "database_url", "postgresql://user:private@remote.example.invalid/test")
    factory(Course, code="SAFE4", name="Car test", vehicle_type="car", price=5000,
            is_per_lesson=False, lesson_count=10, lesson_minutes=45, simulator_sessions=0,
            includes_licence=False, includes_pickup=False, extra_lesson_price=450,
            gst_rate=18, min_age=18, is_active=True)
    monkeypatch.setattr(seed, "SessionLocal", lambda: db)
    monkeypatch.setattr(sys, "argv", ["seed_workflow_test_data.py", "--apply"])
    try:
        seed.main()
    except RuntimeError as exc:
        assert "remote database writes are blocked" in str(exc)
    else:
        raise AssertionError("Expected remote apply to be blocked")


def test_remote_seed_requires_explicit_authorization_and_matching_review(db, factory, monkeypatch, tmp_path):
    from app.core.config import settings
    monkeypatch.setattr(settings, "app_env", "development")
    course = factory(Course, code="REVIEW1", name="Review Car", vehicle_type="car", price=5000,
                     is_per_lesson=False, lesson_count=10, lesson_minutes=45, simulator_sessions=0,
                     includes_licence=False, includes_pickup=False, extra_lesson_price=450,
                     gst_rate=18, min_age=18, is_active=True)
    for i in range(4):
        user = factory(User, full_name=f"Review Instructor {i}", email=f"review{i}@fixture.test",
                       role="instructor", password_hash="existing")
        factory(Instructor, user_id=user.id, gender="other", shift="both", hourly_rate=250,
                can_teach_car=True, can_teach_scooter=True)
    factory(Vehicle, registration_no="REV001", display_name="Review Car", vehicle_type="car",
            status="active", odometer_km=1000)
    factory(Skill, code="REVIEW_SKILL", name="Review skill", vehicle_type="car", sort_order=1)
    proposal = seed.plan(db)
    identity = {"project_ref": "abcdefghijklmnopqrst", "database": "postgres", "schema": "public"}
    receipt_path = tmp_path / "review-plan.json"
    receipt = seed.write_review_plan(receipt_path, proposal, identity)
    base = dict(expected_project_ref=identity["project_ref"], reviewed_plan=str(receipt_path),
                reviewed_sha256=receipt["sha256"])
    import pytest
    with pytest.raises(RuntimeError, match="Remote writes require"):
        seed.verify_supabase_approval(proposal, identity, authorized=False,
                                      approval_value=None, **base)
    with pytest.raises(RuntimeError, match="hash mismatch"):
        seed.verify_supabase_approval(proposal, identity, authorized=True,
                                      approval_value="I_APPROVE_INSERT_ONLY", reviewed_sha256="0" * 64,
                                      expected_project_ref=identity["project_ref"], reviewed_plan=str(receipt_path))
    assert seed.verify_supabase_approval(proposal, identity, authorized=True,
        approval_value="I_APPROVE_INSERT_ONLY", **base) == receipt["sha256"]


def test_supabase_identity_requires_direct_matching_project_and_public_database(monkeypatch):
    from types import SimpleNamespace
    from app.core.config import settings
    import pytest
    project_ref = "abcdefghijklmnopqrst"
    url = f"postgresql://seed:private@db.{project_ref}.supabase.co:5432/postgres"
    monkeypatch.setattr(settings, "database_url", url)
    class FakeDB:
        def get_bind(self):
            return SimpleNamespace(engine=SimpleNamespace(url=url))
        def execute(self, query):
            return SimpleNamespace(one=lambda: ("postgres", "public"))
    assert seed._supabase_identity(FakeDB(), project_ref)["project_ref"] == project_ref
    with pytest.raises(RuntimeError, match="does not match"):
        seed._supabase_identity(FakeDB(), "zyxwvutsrqponmlkjihgfe")
    monkeypatch.setattr(FakeDB, "execute", lambda self, query: SimpleNamespace(one=lambda: ("other", "public")))
    with pytest.raises(RuntimeError, match="postgres/public"):
        seed._supabase_identity(FakeDB(), project_ref)


def test_demo_password_must_be_explicit_and_strong(monkeypatch):
    import pytest
    monkeypatch.delenv("FIRSTGEAR_DEMO_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="FIRSTGEAR_DEMO_PASSWORD"):
        seed.demo_password()
    monkeypatch.setenv("FIRSTGEAR_DEMO_PASSWORD", "preview123")
    with pytest.raises(RuntimeError, match="12–72"):
        seed.demo_password()
