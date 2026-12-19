import json
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.modules.game.models import GameAnswer, GameCheckpointEvent, GameSession, PracticeQuestion

SPEED_CHECKPOINT_LIMIT_KMH = 30
STOP_CHECKPOINT_LIMIT_KMH = 1.5
SPEED_CHECKPOINT_POINTS = 50
STOP_CHECKPOINT_POINTS = 100
MISSED_CHECKPOINT_PENALTY = 25
RULES_COACH_FALLBACK = "Use the 30 km/h sign to pace your approach, then make a complete stop before the STOP line. Read each checkpoint message before continuing."


def game_briefing() -> dict:
    """Return a short AI explanation anchored to the game's fixed rules."""
    key = settings.groq_api_key.get_secret_value().strip() if settings.groq_api_key else ""
    if not settings.ai_enabled or not key:
        return {"mode": "rules", "coach_message": RULES_COACH_FALLBACK}
    instructions = (
        "Explain these exact Road Rush practice rules to a new learner in one friendly, "
        "brief sentence: cross the 30 km/h checkpoint at or below 30 km/h; make a full "
        "stop before the STOP line (the game accepts 1.5 km/h or lower); use the displayed "
        "keyboard or touch controls; read checkpoint feedback before continuing. "
        "Do not change thresholds, add legal claims, or invent game mechanics. "
        "Return JSON with exactly one string field named coach_message."
    )
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": "Bearer " + key},
            json={"model": settings.groq_model, "temperature": 0.2,
                  "max_completion_tokens": 120,
                  "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": instructions},
                               {"role": "user", "content": "Give me my pre-drive briefing."}]},
            timeout=httpx.Timeout(4, connect=2),
        )
        response.raise_for_status()
        payload = json.loads(response.json()["choices"][0]["message"]["content"])
        message = payload.get("coach_message")
        if (not isinstance(message, str) or not 20 <= len(message.strip()) <= 240
                or "30" not in message or "stop" not in message.casefold()):
            raise ValueError("Groq briefing did not preserve the fixed game rules")
        return {"mode": "groq", "coach_message": message.strip()}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        return {"mode": "rules", "coach_message": RULES_COACH_FALLBACK}


def _error(status: int, code: str, message: str, details: dict | None = None) -> AppError:
    return AppError(status, code, message, details)


def _learner_id(actor) -> int:
    learner_id = getattr(actor, "learner_id", None)
    if learner_id is None:
        raise _error(403, "FORBIDDEN", "A learner account is required to play.")
    return learner_id


def start_session(db: Session, actor, vehicle_type: str, level: str = "city") -> dict:
    learner_id = _learner_id(actor)
    session = GameSession(learner_id=learner_id, vehicle_type=vehicle_type, level=level, question_ids=[], score=0, correct_count=0, wrong_count=0, streak=0, lives=3, status="playing")
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "vehicle_type": session.vehicle_type, "level": session.level, "score": session.score, "lives": session.lives, "status": session.status}


def record_checkpoint(db: Session, actor, session_id: int, checkpoint_code: str, speed_kmh: float) -> dict:
    learner_id = _learner_id(actor)
    session = db.scalar(select(GameSession).where(GameSession.id == session_id).with_for_update())
    if session is None or session.learner_id != learner_id:
        raise _error(404, "NOT_FOUND", "Game session was not found.")
    if session.status != "playing":
        raise _error(409, "INVALID_TRANSITION", "This game session is no longer accepting checkpoints.")
    if db.scalar(select(GameCheckpointEvent.id).where(
        GameCheckpointEvent.session_id == session_id,
        GameCheckpointEvent.checkpoint_code == checkpoint_code,
    )):
        raise _error(409, "CHECKPOINT_ALREADY_RECORDED", "This checkpoint has already been recorded.")
    if checkpoint_code == "stop" and not db.scalar(select(GameCheckpointEvent.id).where(
        GameCheckpointEvent.session_id == session_id,
        GameCheckpointEvent.checkpoint_code == "speed",
    )):
        raise _error(409, "INVALID_CHECKPOINT_ORDER", "Reach the speed checkpoint before the STOP checkpoint.")

    passed = speed_kmh <= (SPEED_CHECKPOINT_LIMIT_KMH if checkpoint_code == "speed" else STOP_CHECKPOINT_LIMIT_KMH)
    points = (SPEED_CHECKPOINT_POINTS if checkpoint_code == "speed" else STOP_CHECKPOINT_POINTS) if passed else -MISSED_CHECKPOINT_PENALTY
    session.score = max(0, session.score + points)
    if passed:
        session.correct_count += 1
    else:
        session.wrong_count += 1
        session.lives = max(0, session.lives - 1)
    if session.lives == 0:
        session.status = "game_over"
        session.ended_at = datetime.now(timezone.utc)

    db.add(GameCheckpointEvent(
        session_id=session.id,
        checkpoint_code=checkpoint_code,
        speed_kmh=speed_kmh,
        passed=passed,
        points=points,
    ))
    try:
        db.commit()
        db.refresh(session)
    except IntegrityError as exc:
        db.rollback()
        raise _error(409, "CHECKPOINT_ALREADY_RECORDED", "This checkpoint has already been recorded.") from exc
    if checkpoint_code == "speed":
        explanation = ("Good control: you crossed the 30 km/h checkpoint within the limit."
                      if passed else "Ease off before the checkpoint; keep your speed at or below 30 km/h.")
    else:
        explanation = ("Safe stop: you reached the STOP line at a near-zero speed."
                      if passed else "Brake earlier; this checkpoint requires 1.5 km/h or less before the STOP line.")
    return {"checkpoint": checkpoint_code, "passed": passed, "speed_kmh": speed_kmh,
            "explanation": explanation, "points": points, "score": session.score,
            "lives": session.lives, "status": session.status}


def finish_session(db: Session, actor, session_id: int) -> dict:
    learner_id = _learner_id(actor)
    session = db.scalar(select(GameSession).where(GameSession.id == session_id).with_for_update())
    if session is None or session.learner_id != learner_id:
        raise _error(404, "NOT_FOUND", "Game session was not found.")
    if session.status == "playing":
        checkpoint_count = db.scalar(select(func.count(GameCheckpointEvent.id)).where(
            GameCheckpointEvent.session_id == session.id,
        )) or 0
        if checkpoint_count < 2:
            raise _error(409, "CHECKPOINTS_INCOMPLETE", "Complete both Road Rush checkpoints before finishing.")
        session.status = "finished"
        session.ended_at = datetime.now(timezone.utc)
    quiz_rows = db.execute(select(PracticeQuestion.category, func.sum(case((GameAnswer.is_correct.is_(True), 1), else_=0)), func.count(GameAnswer.id)).join(GameAnswer, GameAnswer.question_id == PracticeQuestion.id).where(GameAnswer.session_id == session.id).group_by(PracticeQuestion.category)).all()
    checkpoint_rows = db.execute(select(GameCheckpointEvent.checkpoint_code, func.sum(case((GameCheckpointEvent.passed.is_(True), 1), else_=0)), func.count(GameCheckpointEvent.id)).where(GameCheckpointEvent.session_id == session.id).group_by(GameCheckpointEvent.checkpoint_code)).all()
    rows = [*quiz_rows, *checkpoint_rows]
    weakest = min(rows, key=lambda row: (row[1] or 0) / row[2] if row[2] else 1, default=None)
    db.commit()
    db.refresh(session)
    return {"session_id": session.id, "score": session.score, "correct_count": session.correct_count, "wrong_count": session.wrong_count, "status": session.status, "weakest_category": weakest[0] if weakest else None, "ended_at": session.ended_at}


def get_my_stats(db: Session, actor) -> dict:
    learner_id = _learner_id(actor)
    rows = db.execute(select(PracticeQuestion.category, func.sum(case((GameAnswer.is_correct.is_(True), 1), else_=0)).label("correct"), func.count(GameAnswer.id).label("total")).join(GameAnswer, GameAnswer.question_id == PracticeQuestion.id).join(GameSession, GameSession.id == GameAnswer.session_id).where(GameSession.learner_id == learner_id).group_by(PracticeQuestion.category)).all()
    accuracy = {category or "general": round(correct * 100 / total, 1) if total else 0 for category, correct, total in rows}
    checkpoint_rows = db.execute(select(GameCheckpointEvent.checkpoint_code, func.sum(case((GameCheckpointEvent.passed.is_(True), 1), else_=0)).label("passed"), func.count(GameCheckpointEvent.id).label("total")).join(GameSession, GameSession.id == GameCheckpointEvent.session_id).where(GameSession.learner_id == learner_id).group_by(GameCheckpointEvent.checkpoint_code)).all()
    accuracy.update({code: round(passed * 100 / total, 1) if total else 0 for code, passed, total in checkpoint_rows})
    best_rows = db.execute(select(GameSession.level, func.max(GameSession.score)).where(GameSession.learner_id == learner_id, GameSession.status.in_(("finished", "game_over"))).group_by(GameSession.level)).all()
    return {"accuracy_by_category": accuracy, "best_scores": dict(best_rows), "unlocked_levels": ["city"]}


def get_leaderboard(db: Session, period: str = "week") -> list[dict]:
    since = datetime.now(timezone.utc) - (timedelta(days=7) if period == "week" else timedelta(days=30))
    from app.modules.learners.models import Learner
    rows = db.execute(select(GameSession.score, Learner.full_name).join(Learner, Learner.id == GameSession.learner_id).where(GameSession.status.in_(("finished", "game_over")), GameSession.started_at >= since).order_by(GameSession.score.desc(), GameSession.ended_at).limit(10)).all()
    return [{"rank": index, "first_name": name.split()[0], "last_initial": (name.split()[-1][0] + ".") if len(name.split()) > 1 else "", "score": score} for index, (score, name) in enumerate(rows, start=1)]


def session_review(db: Session, actor, session_id: int) -> dict:
    """Coach from stored results; never let generated prose change the score."""
    session = db.scalar(select(GameSession).where(
        GameSession.id == session_id, GameSession.learner_id == _learner_id(actor),
    ))
    if session is None:
        raise _error(404, "NOT_FOUND", "Game session was not found.")
    if session.status not in ("finished", "game_over"):
        raise _error(409, "INVALID_TRANSITION", "Finish this run before requesting a review.")
    events = db.scalars(select(GameCheckpointEvent).where(
        GameCheckpointEvent.session_id == session.id,
    ).order_by(GameCheckpointEvent.id)).all()
    checks = []
    for event in events:
        if event.checkpoint_code == "speed":
            advice = ("Good speed control. Keep approaching the sign at 30 km/h or below."
                      if event.passed else "Ease off earlier and reach the speed checkpoint at 30 km/h or below.")
        else:
            advice = ("You passed the game's stop check. Keep practising a complete stop before the line."
                      if event.passed else "Brake earlier and aim for a complete stop before the STOP line.")
        checks.append({"checkpoint": event.checkpoint_code, "passed": event.passed,
                       "speed_kmh": event.speed_kmh, "advice": advice})
    if not checks:
        return {"mode": "rules", "summary": "No driving checkpoint records are available for this run.", "checks": []}
    failed = [check for check in checks if not check["passed"]]
    summary = ("Good control on the recorded checks. Repeat the route to build consistent habits."
               if not failed else "Focus your next run on " + " and ".join(
                   "slowing down before the speed sign" if check["checkpoint"] == "speed"
                   else "braking before the STOP line" for check in failed) + ".")
    fallback = {"mode": "rules", "summary": summary, "checks": checks}
    key = settings.groq_api_key.get_secret_value().strip() if settings.groq_api_key else ""
    if not settings.ai_enabled or not key:
        return fallback
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": "Bearer " + key},
            json={"model": settings.groq_model, "temperature": 0.2,
                  "max_completion_tokens": 200, "response_format": {"type": "json_object"},
                  "messages": [
                      {"role": "system", "content": (
                          "You coach a browser driving practice game. Return JSON with one summary string, "
                          "at most 600 characters, in 2-3 short sentences. Use only the supplied recorded "
                          "checks and advice. Mention what went well and the next practice priority. "
                          "Do not invent incidents, scores, mechanics, or licensing/pass certification claims. "
                          "Speed limit is 30 km/h. The stop check accepts <=1.5 km/h, but coach a complete stop. "
                          "These are game observations, not a real-world driving assessment.")},
                      {"role": "user", "content": json.dumps({"checks": checks})},
                  ]},
            timeout=httpx.Timeout(4, connect=2),
        )
        response.raise_for_status()
        payload = json.loads(response.json()["choices"][0]["message"]["content"])
        message = payload.get("summary")
        if not isinstance(message, str) or not 20 <= len(message.strip()) <= 600:
            return fallback
        return {"mode": "groq", "summary": message.strip(), "checks": checks}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return fallback
