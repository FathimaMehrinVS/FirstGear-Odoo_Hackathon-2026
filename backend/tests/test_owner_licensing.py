from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from app.modules.billing.service import create_course_invoice, record_payment
from app.modules.billing.schemas import PaymentCreate
from app.modules.crm.models import Course
from app.modules.fleet.models import VehicleEvent
from app.modules.licensing.service import six_months
from app.modules.learners.models import Learner
from app.modules.scheduling import service as scheduling
from app.modules.scheduling.models import Lesson


def test_licence(client, db, auth_headers, make_vehicle, make_enrollment, make_instructor):
    assert six_months(date(2023, 8, 31)) == date(2024, 2, 29)
    staff = dict(auth_headers("staff"), **{"Idempotency-Key":"first-attempt"})
    learner = auth_headers("learner")
    enr = make_enrollment()
    db.get(Course, enr.course_id).includes_licence = True
    make_instructor()
    car = make_vehicle()
    db.commit()
    url = "/v1/licences"
    app = client.post(f"{url}/enrollments/{enr.id}", headers=staff).json()
    assert client.get(url, headers=learner).json() == []
    url += "/" + str(app["id"])
    now = datetime.now(scheduling.LOCAL)
    assert client.patch(url+"/issue", headers=staff,
                        json=dict(number="local", issued_on=now.date().isoformat())).status_code == 409
    assert client.patch(url+"/stage", headers=learner,
                        json={"stage":"docs_collected"}).status_code == 403
    assert client.patch(url+"/stage", headers=staff,
                        json={"stage":"ll_applied"}).status_code == 409
    for stage in ("docs_collected", "ll_applied"):
        response = client.patch(url+"/stage", headers=staff, json={"stage":stage})
        assert response.status_code == 200
        assert response.json()["stage"] == stage
    issue = client.patch(url+"/issue", headers=staff,
                         json=dict(number="local", issued_on=now.date().isoformat()))
    assert issue.status_code == 200

    def book(day):
        at = now.replace(hour=9, minute=0, second=0, microsecond=0)+timedelta(days=day)
        return client.post(url+"/attempts", headers=staff, json={"starts_at":at.isoformat()})

    assert book(29).status_code == 422
    assert book(190).status_code == 422
    car.status = "breakdown"
    db.commit()
    assert book(30).status_code == 409
    car.status = "active"
    db.commit()
    for day, result in [(30,"failed"), (31,"passed")]:
        staff["Idempotency-Key"] = f"attempt-{day}"
        resp = book(day)
        assert resp.status_code == 200
        assert book(day).json() == resp.json()
        attempt = resp.json()
        path = url+"/attempts/"+str(attempt["attempt_id"])
        lesson = db.get(Lesson, attempt["lesson_id"])
        assert lesson.vehicle_id == car.id
        assert client.patch(path, headers=staff, json={"result":result}).status_code == 409
        lesson.starts_at = now - timedelta(hours=1)
        lesson.ends_at = now
        db.commit()
        assert client.patch(path, headers=staff, json={"result":result}).json()["stage"] == "dl_"+result
    staff["Idempotency-Key"] = "after-pass"
    assert book(32).status_code == 409


def test_reports(client, db, make_vehicle, make_instructor, make_enrollment, factory, auth_headers):
    owner, learner, staff = (auth_headers(r) for r in ("owner","learner","staff"))
    profile = db.scalar(select(Learner).where(Learner.user_id.is_not(None)))
    enr = make_enrollment(profile)
    bill = create_course_invoice(db, profile, enr)
    record_payment(db, bill.id, PaymentCreate(amount="250.25", method="upi"), "payment1")
    now = datetime.now(scheduling.LOCAL)
    car, teacher = make_vehicle(), make_instructor()
    factory(VehicleEvent, vehicle_id=car.id, event_type="repair", event_date=now.date(), cost=150)
    factory(Lesson, learner_id=profile.id, enrollment_id=enr.id, instructor_id=teacher.id,
            starts_at=scheduling.utc(now), ends_at=scheduling.utc(now)+timedelta(minutes=45),
            status="completed", lesson_type="course")
    db.commit()
    url = f"/v1/reports/summary?from={now.date()}&to={now.date()}"
    assert client.get(url, headers=staff).status_code == 403
    data = client.get(url, headers=owner).json()
    assert Decimal(str(data["collections"])) == Decimal("250.25")
    assert Decimal(str(data["dues"])) == Decimal("8599.75")
    assert data["pass_rate"] is None and data["conversion"] is None
    assert float(data["costs"]) == 150
    assert float(data["compensation"][str(teacher.id)]) == 187.5
    assert client.get("/v1/reports/operations", headers=staff).json()["active_enrollments"] == 1
    assert client.get("/v1/learners/me/dashboard", headers=learner).json()["enrollments"][0]["balance"]["remaining"] == 19
    bill.status = "void"
    db.commit()
    assert float(client.get(url, headers=owner).json()["collections"]) == 0
