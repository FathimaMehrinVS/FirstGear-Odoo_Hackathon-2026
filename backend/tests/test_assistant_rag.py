from pydantic import SecretStr


def test_grounded_answer_uses_only_scoped_context_and_redacts_question(monkeypatch):
    from app.modules.assistant import provider

    captured = {}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": '{"answer":"Your next class is Tuesday at 10:00."}'}}]}

    def fake_post(url, *, headers, json, timeout):
        captured.update(url=url, headers=headers, payload=json)
        return Response()

    monkeypatch.setattr(provider, "enabled", lambda: True)
    monkeypatch.setattr(provider.settings, "groq_api_key", SecretStr("test-only-secret"))
    monkeypatch.setattr(provider.httpx, "post", fake_post)
    answer = provider.grounded_answer(
        "When is my next lesson? Contact me at learner@example.test, phone 9876543210",
        "learner", "next", "Your next class is Tuesday at 10:00.")

    assert answer == "Your next class is Tuesday at 10:00."
    assert captured["url"].endswith("/chat/completions")
    assert captured["headers"]["Authorization"] == "Bearer test-only-secret"
    system, user = captured["payload"]["messages"]
    assert "role (learner)" in system["content"]
    assert "topic (next)" in system["content"]
    assert "Tuesday at 10:00" in system["content"]
    assert "learner@example.test" not in user["content"]
    assert "9876543210" not in user["content"]


def test_chat_passes_role_scoped_database_result_to_grounded_answer(client, auth_headers, monkeypatch):
    from app.modules.assistant import provider

    captured = {}
    monkeypatch.setattr(provider, "classify", lambda message, allowed: "dues")

    def grounded(message, role, topic, context):
        captured.update(message=message, role=role, topic=topic, context=context)
        return "The database shows the current school balance."

    monkeypatch.setattr(provider, "grounded_answer", grounded)
    response = client.post("/v1/assistant/chat", headers=auth_headers("staff"),
                           json={"message": "Summarize current outstanding dues"})

    assert response.status_code == 200
    assert response.json()["answer"] == "The database shows the current school balance."
    assert response.json()["source"] == "Front office"
    assert response.json()["mode"] == "Groq + database context"
    assert captured["role"] == "staff" and captured["topic"] == "dues"
    assert captured["context"].startswith("Outstanding fees total ₹")


def test_grounded_answer_falls_back_when_provider_fails(monkeypatch):
    from app.modules.assistant import provider

    monkeypatch.setattr(provider, "enabled", lambda: True)

    def fail(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(provider.httpx, "post", fail)
    assert provider.grounded_answer("my next lesson", "learner", "next", "Tuesday at 10:00") is None
