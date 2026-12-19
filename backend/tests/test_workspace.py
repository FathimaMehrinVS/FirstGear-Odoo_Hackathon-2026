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
