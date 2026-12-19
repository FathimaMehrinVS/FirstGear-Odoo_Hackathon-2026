"""Safety tests for insert-only workflow seed planning."""
from datetime import date
from app.modules.auth.models import User
from app.modules.crm.models import Course, Enquiry
from app.modules.billing.models import Invoice, InvoiceItem, Payment
from app.modules.fleet.models import Vehicle
from app.modules.instructors.models import Instructor, InstructorAbsence
from app.modules.licensing.models import LicenceApplication
from app.modules.learners.models import Learner
from app.modules.scheduling.models import Lesson, LessonSkillRating, Skill
from scripts import seed_workflow_test_data as seed


def test_plan_reuses_course_and_reports_only_missing_test_records(db, factory, monkeypatch, client):
    from app.core.config import settings
    monkeypatch.setattr(settings, "app_env", "test")
    course = factory(Course, code="SAFE1", name="Car test", vehicle_type="car", price=5000,
                     is_per_lesson=False, lesson_count=10, lesson_minutes=45, simulator_sessions=0,
                     includes_licence=False, includes_pickup=False, extra_lesson_price=450,
                     gst_rate=18, min_age=18, is_active=True)
    factory(Course, code="SAFE2", name="Car licence test", vehicle_type="car", price=6500,
            is_per_lesson=False, lesson_count=10, lesson_minutes=45, simulator_sessions=0,
            includes_licence=True, includes_pickup=False, extra_lesson_price=450,
            gst_rate=18, min_age=18, is_active=True)
    for i in range(4):
        user = factory(User, full_name=f"Instructor {i}", email=f"instructor{i}@fixture.test",
                        role="instructor", password_hash="unused")
        factory(Instructor, user_id=user.id, gender="other", shift="both", hourly_rate=250,
                can_teach_car=True, can_teach_scooter=True)
    factory(Vehicle, registration_no="SAFE001", display_name="Seed Car", vehicle_type="car",
            status="active", odometer_km=1000)
    skill = factory(Skill, code="SAFE_SKILL", name="Safe control", vehicle_type="car", sort_order=1)
    before = (course.name, course.price, course.lesson_count)
    proposal = seed.plan(db)
    assert len(proposal["courses"]) == 2
    assert proposal["conflicts"] == []
    assert len(proposal["missing_roles"]) == 15
    seed.seed(db, proposal)
    db.flush()
    first_counts = (db.query(Learner).count(), db.query(Enquiry).count(), db.query(Lesson).count(),
                    db.query(LessonSkillRating).count(), db.query(Invoice).count(), db.query(InvoiceItem).count(),
                    db.query(Payment).count(), db.query(InstructorAbsence).count(),
                    db.query(LicenceApplication).count())
    assert first_counts == (14, 12, 26, 15, 11, 11, 5, 2, 3)
    after_first = seed.plan(db)
    seed.seed(db, after_first)
    db.flush()
    assert (db.query(Learner).count(), db.query(Enquiry).count(), db.query(Lesson).count(),
            db.query(LessonSkillRating).count(), db.query(Invoice).count(),
            db.query(InvoiceItem).count(), db.query(Payment).count(), db.query(InstructorAbsence).count(),
            db.query(LicenceApplication).count()) == first_counts
    assert (course.name, course.price, course.lesson_count) == before
    response = client.post("/v1/auth/login", json={"email": "learner@demo.test", "password": seed.PASSWORD})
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
