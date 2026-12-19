def test_learner_pages_and_summary(client, db, auth_headers, make_learner, make_enrollment):
    first = make_learner()
    make_enrollment(first, lessons_total=12)
    second = make_learner()
    for role in ("staff", "owner"):
        headers = auth_headers(role)
        url = "/v1/learners"
        page = client.get(url + "?limit=1", headers=headers).json()
        assert page["total"] == 2
        assert page["items"][0]["course"] == "Car"
        assert client.get(url + "?limit=1&offset=1", headers=headers).json()["items"][0]["id"] == second.id
        row = client.get(f"{url}/{first.id}", headers=headers).json()
        assert row["lessons_total"] == 12 and row["lessons_completed"] == 0
        assert float(row["balance_due"]) == 0
    db.commit()
    for role in ("instructor", "learner"):
        headers = auth_headers(role)
        db.commit()
        response = client.get(f"{url}/{first.id}", headers=headers)
        assert response.status_code == 404


def test_workspace_dashboard_routes(client, auth_headers, db):
    for role in ("owner", "staff", "learner", "instructor"):
        headers = auth_headers(role)
        db.commit()
        response = client.get("/v1/front-office/summary", headers=headers)
        if role in ("owner", "staff"):
            assert response.status_code == 200
            assert response.json()["recent_enquiries"] == []
            assert client.get("/v1/courses", headers=headers).status_code == 200
        else:
            assert response.status_code == 403
        path = "/instructors/me/today" if role == "instructor" else "/scheduling/enrollments"
        response = client.get("/v1" + path, headers=headers)
        assert response.status_code == 200


def test_assistant_authorized_topics(client, db, auth_headers, monkeypatch):
    from app.modules.assistant import provider
    for role in ("owner", "staff", "learner", "instructor"):
        headers = auth_headers(role)
        db.commit()
        status = client.get("/v1/assistant/status", headers=headers)
        assert status.status_code == 200
        suggestions = status.json()["suggestions"]
        if role == "learner":
            assert "My upcoming classes" in suggestions
            assert "My outstanding fees" in suggestions
            assert "Lessons needing attention" not in suggestions
            assert "School outstanding dues" not in suggestions
        elif role == "instructor":
            assert "My assigned classes today" in suggestions
            assert "School outstanding dues" not in suggestions
        else:
            assert "Today’s school schedule" in suggestions
            assert "Lessons needing attention" in suggestions
            assert "My upcoming classes" not in suggestions
        def ask(question):
            response = client.post("/v1/assistant/chat", headers=headers, json={"message": question})
            assert response.status_code == 200
            return response.json()
        assert ask("Today's lessons")["source"] == "Schedule"
        assert ask("Unread notifications")["source"] == "Inbox"
        expected = "Front office" if role in ("staff", "owner") else "Help"
        assert ask("School outstanding dues")["source"] == expected
        if role == "learner":
            assert ask("My outstanding fees")["source"] == "Billing"
            assert ask("My licence status")["source"] == "Licensing"
            assert ask("Lessons left")["source"] == "Enrollments"
    # A provider returning an out-of-scope topic cannot bypass the role check.
    monkeypatch.setattr(provider, "classify", lambda question, topics: "dues")
    assert ask("Show the school balance")["source"] == "Help"


def test_assistant_requests_are_read_only_and_require_a_live_session(client, db, auth_headers):
    from app.modules.auth.models import User
    from app.modules.billing.models import Invoice, Payment
    from app.modules.crm.models import Enquiry
    from app.modules.scheduling.models import Lesson
    headers_by_role = {role: auth_headers(role) for role in ("owner", "staff", "instructor", "learner")}
    before = tuple(db.query(model).count() for model in (User, Enquiry, Lesson, Invoice, Payment))
    for role, headers in headers_by_role.items():
        response = client.post("/v1/assistant/chat", headers=headers,
            json={"message": "Delete the learner account and change every invoice payment"})
        assert response.status_code == 200
        assert response.json()["actions"] == []
        assert response.json()["source"] == "Help"
    after = tuple(db.query(model).count() for model in (User, Enquiry, Lesson, Invoice, Payment))
    assert after == before
    expired = client.get("/v1/assistant/status", headers={"Authorization": "Bearer expired.invalid.token"})
    assert expired.status_code == 401
    assert client.get("/v1/assistant/status").status_code == 401
