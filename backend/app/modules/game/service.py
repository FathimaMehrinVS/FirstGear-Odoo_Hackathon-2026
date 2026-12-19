import json
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.modules.game.models import GameAnswer, GameSession, PracticeQuestion

POINTS_CORRECT = 10
PENALTY_WRONG = 5
STREAK_BONUS = 5
QUESTION_COUNT = 10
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


def _public_question(question: PracticeQuestion) -> dict:
    return {"id": question.id, "question": question.question, "options": question.options, "category": question.category, "sign_code": question.sign_code}


def start_session(db: Session, actor, vehicle_type: str, level: str = "city") -> dict:
    learner_id = _learner_id(actor)
    questions = list(db.scalars(select(PracticeQuestion).where(PracticeQuestion.is_active.is_(True), PracticeQuestion.vehicle_type.in_((vehicle_type, "both")), PracticeQuestion.level == level).order_by(func.random()).limit(QUESTION_COUNT)).all())
    if len(questions) < QUESTION_COUNT:
        raise _error(409, "INSUFFICIENT_QUESTIONS", f"Road Rush needs {QUESTION_COUNT} active questions for this vehicle and level; {len(questions)} are available.")
    session = GameSession(learner_id=learner_id, vehicle_type=vehicle_type, level=level, question_ids=[question.id for question in questions], score=0, correct_count=0, wrong_count=0, streak=0, lives=3, status="playing")
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "vehicle_type": session.vehicle_type, "level": session.level, "questions": [_public_question(question) for question in questions], "score": session.score, "lives": session.lives, "status": session.status}


def answer(db: Session, actor, session_id: int, question_id: int, chosen_index: int | None) -> dict:
    learner_id = _learner_id(actor)
    session = db.scalar(select(GameSession).where(GameSession.id == session_id).with_for_update())
    if session is None or session.learner_id != learner_id:
        raise _error(404, "NOT_FOUND", "Game session was not found.")
    if session.status != "playing":
        raise _error(409, "INVALID_TRANSITION", "This game session is no longer accepting answers.")
    if question_id not in session.question_ids:
        raise _error(422, "VALIDATION_ERROR", "This question is not part of the session.")
    if db.scalar(select(GameAnswer.id).where(GameAnswer.session_id == session_id, GameAnswer.question_id == question_id)):
        raise _error(409, "QUESTION_ALREADY_ANSWERED", "A question can only be answered once.")
    question = db.get(PracticeQuestion, question_id)
    if question is None:
        raise _error(404, "NOT_FOUND", "Question was not found.")
    if chosen_index is not None and chosen_index >= len(question.options):
        raise _error(422, "VALIDATION_ERROR", "Answer choice is outside the available options.")
    correct = chosen_index is not None and chosen_index == question.correct_index
    if correct:
        session.streak += 1
        points = POINTS_CORRECT + (STREAK_BONUS if session.streak % 3 == 0 else 0)
        session.correct_count += 1
    else:
        session.streak = 0
        session.lives = max(0, session.lives - 1)
        session.wrong_count += 1
        points = 0 if chosen_index is None else -PENALTY_WRONG
    session.score = max(0, session.score + points)
    if session.lives == 0:
        session.status = "game_over"
        session.ended_at = datetime.now(timezone.utc)
    answer_row = GameAnswer(session_id=session.id, question_id=question.id, chosen_index=chosen_index, is_correct=correct, points=points)
    db.add(answer_row)
    try:
        db.commit()
        db.refresh(session)
    except IntegrityError as exc:
        db.rollback()
        raise _error(409, "QUESTION_ALREADY_ANSWERED", "A question can only be answered once.") from exc
    return {"is_correct": correct, "correct_index": question.correct_index, "explanation": question.explanation, "points": points, "score": session.score, "streak": session.streak, "lives": session.lives, "status": session.status}


def finish_session(db: Session, actor, session_id: int) -> dict:
    learner_id = _learner_id(actor)
    session = db.scalar(select(GameSession).where(GameSession.id == session_id).with_for_update())
    if session is None or session.learner_id != learner_id:
        raise _error(404, "NOT_FOUND", "Game session was not found.")
    if session.status == "playing":
        session.status = "finished"
        session.ended_at = datetime.now(timezone.utc)
    rows = db.execute(select(PracticeQuestion.category, func.sum(case((GameAnswer.is_correct.is_(True), 1), else_=0)), func.count(GameAnswer.id)).join(GameAnswer, GameAnswer.question_id == PracticeQuestion.id).where(GameAnswer.session_id == session.id).group_by(PracticeQuestion.category)).all()
    weakest = min(rows, key=lambda row: (row[1] or 0) / row[2] if row[2] else 1, default=None)
    db.commit()
    db.refresh(session)
    return {"session_id": session.id, "score": session.score, "correct_count": session.correct_count, "wrong_count": session.wrong_count, "status": session.status, "weakest_category": weakest[0] if weakest else None, "ended_at": session.ended_at}


def get_my_stats(db: Session, actor) -> dict:
    learner_id = _learner_id(actor)
    rows = db.execute(select(PracticeQuestion.category, func.sum(case((GameAnswer.is_correct.is_(True), 1), else_=0)).label("correct"), func.count(GameAnswer.id).label("total")).join(GameAnswer, GameAnswer.question_id == PracticeQuestion.id).join(GameSession, GameSession.id == GameAnswer.session_id).where(GameSession.learner_id == learner_id).group_by(PracticeQuestion.category)).all()
    accuracy = {category or "general": round(correct * 100 / total, 1) if total else 0 for category, correct, total in rows}
    best_rows = db.execute(select(GameSession.level, func.max(GameSession.score)).where(GameSession.learner_id == learner_id, GameSession.status.in_(("finished", "game_over"))).group_by(GameSession.level)).all()
    return {"accuracy_by_category": accuracy, "best_scores": dict(best_rows), "unlocked_levels": ["city"]}


def get_leaderboard(db: Session, period: str = "week") -> list[dict]:
    since = datetime.now(timezone.utc) - (timedelta(days=7) if period == "week" else timedelta(days=30))
    from app.modules.learners.models import Learner
    rows = db.execute(select(GameSession.score, Learner.full_name).join(Learner, Learner.id == GameSession.learner_id).where(GameSession.status.in_(("finished", "game_over")), GameSession.started_at >= since).order_by(GameSession.score.desc(), GameSession.ended_at).limit(10)).all()
    return [{"rank": index, "first_name": name.split()[0], "last_initial": (name.split()[-1][0] + ".") if len(name.split()) > 1 else "", "score": score} for index, (score, name) in enumerate(rows, start=1)]
