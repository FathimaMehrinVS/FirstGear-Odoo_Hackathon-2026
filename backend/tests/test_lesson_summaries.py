from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.security import create_access_token
from app.modules.notifications.models import Notification
from app.modules.scheduling.models import Lesson, Skill


def test_lesson_labels_and_outcome_events_are_transactional(
        client, db, factory, make_user, make_instructor, make_enrollment, make_vehicle):
    user = make_user("instructor")
    teacher = make_instructor(user_id=user.id)
    enrollment = make_enrollment()
    learner_user = make_user("learner")
    from app.modules.learners.models import Learner
    db.get(Learner, enrollment.learner_id).user_id = learner_user.id
    vehicle = make_vehicle()
    skill = factory(Skill, code="PARK", name="Parking", vehicle_type="car")
    now = datetime.now(timezone.utc)
    headers = {"Authorization": f"Bearer {create_access_token(user.id, user.password_hash)}"}
    lessons = []
    for index, state in enumerate(("completed", "no_show")):
        starts = now - timedelta(minutes=10 - index * 2)
        lesson = factory(Lesson, learner_id=enrollment.learner_id, enrollment_id=enrollment.id,
                         instructor_id=teacher.id, vehicle_id=vehicle.id, starts_at=starts,
                         ends_at=starts + timedelta(minutes=45), lesson_type="course",
                         status="scheduled", created_by=user.id, idempotency_key=f"summary-{index}")
        lessons.append(lesson)
    db.flush()

    summaries = client.get("/v1/instructors/me/today", headers=headers)
    assert summaries.status_code == 200
    assert summaries.json()[0]["instructor_label"] == user.full_name
    assert summaries.json()[0]["vehicle_label"] == vehicle.display_name

    completed = client.post(f"/v1/lessons/{lessons[0].id}/complete", headers=headers,
                            json={"ratings": {str(skill.id): 4}, "remarks": "Safe parking"})
    no_show = client.post(f"/v1/lessons/{lessons[1].id}/no-show", headers=headers)
    assert completed.status_code == 200 and no_show.status_code == 200
    assert client.post(f"/v1/lessons/{lessons[0].id}/complete", headers=headers,
                       json={"ratings": {str(skill.id): 4}}).status_code == 409
    kinds = set(db.scalars(select(Notification.kind).where(Notification.user_id == learner_user.id)).all())
    assert {"lesson_completed", "lesson_no_show"} <= kinds
