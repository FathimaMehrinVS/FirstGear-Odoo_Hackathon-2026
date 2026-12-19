import pytest

from app.core.security import hash_password
from app.modules.notifications.models import Notification


@pytest.fixture(scope="module")
def credential():
    return hash_password("valid test password")


def sign_in(client, user, password):
    response = client.post("/v1/auth/login", json={"email": user.email, "password": password})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.mark.parametrize("role", ["owner", "staff", "learner", "instructor"])
def test_account_flow(role, client, db, credential, make_user, make_instructor, make_learner, factory):
    user = make_user(role)
    user.password_hash = credential
    if role == "learner":
        make_learner(user_id=user.id)
    if role == "instructor":
        make_instructor(user_id=user.id)
    alert = factory(Notification, user_id=user.id, channel="in_app", kind="lesson", message="Scheduled")
    other = factory(Notification, user_id=make_user("staff").id, channel="in_app", kind="lesson", message="Other")
    db.commit()
    h = sign_in(client, user, "valid test password")
    def get(path):
        return client.get("/v1/" + path, headers=h)
    assert get("auth/me").json()["role"] == role
    response = client.patch("/v1/auth/me", headers=h, json={"full_name":"River Test","phone":"9876543210"})
    assert response.status_code == 200
    assert get("auth/me").json()["full_name"] == "River Test"
    assert len(get("notifications").json()) == 1
    assert client.patch(f"/v1/notifications/{other.id}/read", headers=h).status_code == 404
    assert client.patch(f"/v1/notifications/{alert.id}/read", headers=h).status_code == 200
    assert get("notifications").json()[0]["is_read"]
    body = {"current_password":"incorrect","password":"new test password"}
    assert client.post("/v1/auth/password", headers=h, json=body).status_code == 403
    body["current_password"] = "valid test password"
    assert client.post("/v1/auth/password", headers=h, json=body).status_code == 200
    assert get("auth/me").status_code == 401
    sign_in(client, user, body["password"])


def test_recovery(client, db, credential, make_user):
    owner, staff = make_user("owner"), make_user("staff")
    owner.password_hash = staff.password_hash = credential
    db.commit()
    h = sign_in(client, owner, "valid test password")
    old = sign_in(client, staff, "valid test password")
    body = {"email": staff.email, "current_password":"valid test password"}
    assert client.post("/v1/admin/recovery", headers=old, json=body).status_code == 403
    result = client.post("/v1/admin/recovery", headers=h, json=body)
    assert result.status_code == 200
    reset = {"token":result.json()["token"], "password":"a replacement password"}
    assert client.post("/v1/auth/reset", json=reset).status_code == 200
    assert client.post("/v1/auth/reset", json=reset).status_code == 404
    assert client.get("/v1/auth/me", headers=old).status_code == 401
    sign_in(client, staff, reset["password"])
