"""Parking practice evaluation. Client telemetry is suitable for practice only."""
import math

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.modules.game.models import ParkingAttempt
from app.modules.game.service import _error, _learner_id


def result(attempt):
    collisions = attempt.telemetry["collisions"]
    advice = ("Good positioning. Repeat the bay entry to build consistency." if attempt.passed and not collisions
              else "You reached the bay. Practise slower approaches to avoid cone and boundary contacts." if attempt.passed
              else "Keep the whole car inside the bay, straighten it, and hold still for two seconds.")
    return {"id": attempt.id, "score": attempt.score, "passed": attempt.passed,
            "collisions": collisions, "elapsed_seconds": attempt.telemetry["elapsed_seconds"], "advice": advice}


def save_attempt(db, actor, body):
    learner_id = _learner_id(actor)
    key = str(body.attempt_key)
    telemetry = body.model_dump(mode="json", exclude={"attempt_key"})
    def existing():
        return db.scalar(select(ParkingAttempt).where(
            ParkingAttempt.learner_id == learner_id, ParkingAttempt.attempt_key == key))
    def replay(attempt):
        if attempt.telemetry != telemetry:
            raise _error(409, "ATTEMPT_KEY_REUSED", "Use a new attempt key for a different parking attempt.")
        return result(attempt)
    previous = existing()
    if previous:
        return replay(previous)
    # Bay centre (0, -10), width 3.6 m, depth 6.5 m; car footprint 2.2 x 4.4 m.
    sin_h, cos_h = abs(math.sin(body.heading)), abs(math.cos(body.heading))
    half_width = 1.1 * cos_h + 2.2 * sin_h
    half_depth = 1.1 * sin_h + 2.2 * cos_h
    parked = (abs(body.x) + half_width <= 1.8 and abs(body.z + 10) + half_depth <= 3.25
              and cos_h >= math.cos(math.radians(12)) and body.speed_kmh <= 0.5 and body.held_seconds >= 2)
    attempt = ParkingAttempt(learner_id=learner_id, attempt_key=key, telemetry=telemetry,
                             score=max(0, 100 - body.collisions * 10) if parked else 0, passed=parked)
    db.add(attempt)
    try:
        db.commit()
        db.refresh(attempt)
    except IntegrityError:
        db.rollback()
        previous = existing()
        if previous:
            return replay(previous)
        raise
    return result(attempt)
