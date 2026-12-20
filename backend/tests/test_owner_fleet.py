from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.modules.fleet.models import VehicleEvent
from app.modules.scheduling.models import Lesson
from app.modules.notifications.service import notify
from app.modules.auth.models import User


def test_fleet_recovery(client, db, make_vehicle, make_instructor, make_enrollment, factory, auth_headers):
    staff = auth_headers("staff")
    owner = auth_headers("owner")
    a, b = make_vehicle(), make_vehicle()
    enr, teacher = make_enrollment(), make_instructor()
    start = (datetime.now(timezone.utc)+timedelta(days=2)).replace(hour=4, minute=0, second=0, microsecond=0)
    lesson = factory(Lesson, learner_id=enr.learner_id, enrollment_id=enr.id, instructor_id=teacher.id,
                     vehicle_id=a.id, starts_at=start, ends_at=start+timedelta(minutes=45), lesson_type="course")
    db.commit()
    assert client.patch(f"/v1/vehicles/{a.id}/status", headers=staff,
                        json={"status":"breakdown"}).status_code == 403
    for vehicle in (a, a, b):
        result = client.patch(f"/v1/vehicles/{vehicle.id}/status", headers=owner, json={"status":"breakdown"})
        assert result.status_code == 200
        assert lesson.vehicle_id == b.id, (result.json(), lesson.needs_attention)
        assert lesson.needs_attention == (vehicle == b)
    assert len(db.scalars(select(VehicleEvent)).all()) == 2


def test_inbox(client, db, auth_headers):
    staff, owner = auth_headers("staff"), auth_headers("owner")
    uid = db.scalar(select(User.id).where(User.role == "staff"))
    db.commit()
    nid = notify(db, 1, uid, "lesson_ready", 1)
    assert notify(db, 1, uid, "lesson_ready", 1) == nid
    db.rollback()
    path = "/v1/notifications"
    assert client.get(path, headers=staff).json() == []
    nid = notify(db, 1, uid, "lesson_ready", 1)
    db.commit()
    assert client.patch(f"{path}/{nid}/read", headers=owner).status_code == 404
    assert client.patch(f"{path}/{nid}/read", headers=staff).status_code == 200
    assert client.get(path, headers=staff).json()[0]["is_read"]
