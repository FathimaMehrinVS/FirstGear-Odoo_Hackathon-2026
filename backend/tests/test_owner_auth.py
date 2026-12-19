from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from sqlalchemy import select
from app.modules.auth.models import AccessGrant, User


def test_learner_activation(client, db, make_enrollment, make_learner, auth_headers):
    learner = make_learner(email="student@example.test")
    make_enrollment(learner)
    headers = dict(auth_headers("staff"), **{"Idempotency-Key": "learner-invite"})
    owner = auth_headers("owner")
    db.commit()
    body = dict(role="learner", learner_id=learner.id, email=learner.email)
    url = "/v1/admin/invitations"
    invite = client.post(url, json=body, headers=headers).json()
    assert "token" not in client.post(url, json=body, headers=headers).json()
    assert not db.get(User, invite["user_id"]).is_active
    assert client.post(url, json={**body, "role":"staff"}, headers=headers).status_code == 403
    credentials = dict(password=token_urlsafe(20), token=invite["token"])
    assert client.post("/v1/auth/activate", json=credentials).status_code == 200
    assert client.post("/v1/auth/activate", json=credentials).status_code == 404
    login = client.post("/v1/auth/login", json=dict(email=learner.email, password=credentials["password"]))
    bearer = {"Authorization": "Bearer " + login.json()["access_token"]}
    assert client.get("/v1/auth/me", headers=bearer).json()["learner_id"] == learner.id
    assert client.patch(f"/v1/admin/users/{learner.user_id}", headers=owner,
                        json={"is_active":False}).status_code == 200
    assert client.get("/v1/auth/me", headers=bearer).status_code == 401


def test_expiry_and_price(client, db, make_enrollment, auth_headers):
    enr = make_enrollment()
    h = dict(auth_headers("owner"), **{"Idempotency-Key":"invite-key"})
    body = dict(role="staff", email="office@example.test", full_name="Staff")
    invite = client.post("/v1/admin/invitations", json=body, headers=h).json()
    db.scalar(select(AccessGrant)).expires_at = datetime.now(timezone.utc)-timedelta(hours=1)
    db.commit()
    result = client.post("/v1/auth/activate", json=dict(token=invite["token"],password=token_urlsafe(20)))
    assert result.status_code == 404
    pricing = dict(price=8000, lesson_count=22, lesson_minutes=45)
    url = f"/v1/admin/courses/{enr.course_id}"
    assert client.patch(url, headers=h, json=pricing).status_code == 200
    assert enr.price_snapshot == 7500 and enr.lessons_total == 20
    assert client.patch(url, headers=h, json={**pricing,"price":-1}).status_code == 422


def test_parent_links(client, db, make_learner, auth_headers, monkeypatch):
    from app.core.config import settings
    learner = make_learner()
    h = auth_headers("staff")
    db.commit()
    url = f"/v1/learners/{learner.id}/parent-link"
    monkeypatch.setattr(settings, "parent_links_enabled", False)
    assert client.get("/v1/parent-sharing", headers=h).json() == {"enabled": False}
    assert client.post(url, headers=h).status_code == 404
    monkeypatch.setattr(settings, "parent_links_enabled", True)
    assert client.get("/v1/parent-sharing", headers=h).json() == {"enabled": True}
    first = client.post(url, headers=h).json()
    assert datetime.fromisoformat(first["expires_at"].replace("Z", "+00:00")).tzinfo is not None
    token = client.post(url, headers=h).json()["token"]
    assert client.get("/v1/parent/" + first["token"]).status_code == 404
    path = "/v1/parent/"+token
    assert client.get(path).status_code == 200
    assert {"due", "invoices"}.isdisjoint(client.get(path).json())
    grant = db.scalar(select(AccessGrant))
    assert token != grant.digest
    grant.expires_at = datetime.now(timezone.utc)-timedelta(hours=1)
    db.commit()
    assert client.get(path).status_code == 404
    path = "/v1/parent/" + client.post(url, headers=h).json()["token"]
    assert client.delete(url, headers=h).status_code == 204
    assert client.get(path).status_code == 404


def test_limits(client, monkeypatch):
    from app.core import login_limits
    monkeypatch.setattr(login_limits, "monotonic", lambda: 1)
    path = "/v1/auth/login"
    assert client.post(path, content=b"a"*8193).status_code == 413
    for _ in range(19):
        assert client.post(path, json={}).status_code == 422
    assert client.post(path, json={}).status_code == 429
    monkeypatch.setattr(login_limits, "monotonic", lambda: 62)
    assert client.post(path, json={}).status_code == 422


def test_provision_on_enrollment(db, make_enrollment, make_learner):
    from app.modules.enrollment.service import enroll
    from app.core.errors import AppError
    import pytest

    course_id = make_enrollment().course_id
    learner = make_learner(email="student@example.test")
    enroll(db, learner.id, course_id, commit=False)
    assert not db.get(User, learner.user_id).is_active
    other = make_learner(email=learner.email)
    with pytest.raises(AppError) as error:
        enroll(db, other.id, course_id, commit=False)
    assert error.value.status == 409
    assert other.user_id is None
