from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.modules.game import service, parking
from app.modules.game.schemas import ParkingAttemptCreate, ParkingAttemptOut, GameBriefingOut, GameReviewOut, GameCheckpointCreate, GameCheckpointOut, GameFinishOut, GameSessionOut, GameStart, GameStatsOut, LeaderboardEntry

router = APIRouter(tags=["Road Rush game"])


@router.get("/game/briefing", response_model=GameBriefingOut)
def get_briefing(_actor=Depends(require_roles("learner"))):
    return service.game_briefing()


@router.post("/game/sessions", response_model=GameSessionOut, status_code=201)
def post_session(body: GameStart, db: Session = Depends(get_db), actor=Depends(require_roles("learner"))):
    return service.start_session(db, actor, body.vehicle_type, body.level)


@router.post("/game/sessions/{session_id}/checkpoints", response_model=GameCheckpointOut)
def post_checkpoint(session_id: int, body: GameCheckpointCreate, db: Session = Depends(get_db), actor=Depends(require_roles("learner"))):
    return service.record_checkpoint(db, actor, session_id, body.checkpoint, body.speed_kmh)


@router.post("/game/sessions/{session_id}/finish", response_model=GameFinishOut)
def post_finish(session_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("learner"))):
    return service.finish_session(db, actor, session_id)


@router.get("/game/me/stats", response_model=GameStatsOut)
def get_stats(db: Session = Depends(get_db), actor=Depends(require_roles("learner"))):
    return service.get_my_stats(db, actor)


@router.get("/game/leaderboard", response_model=list[LeaderboardEntry])
def get_leaderboard(period: str = Query(default="week", pattern="^(week|month)$"), db: Session = Depends(get_db), _actor=Depends(require_roles("owner", "staff", "instructor", "learner"))):
    return service.get_leaderboard(db, period)


@router.get("/game/sessions/{session_id}/review", response_model=GameReviewOut)
def get_review(session_id: int, db: Session = Depends(get_db), actor=Depends(require_roles("learner"))):
    return service.session_review(db, actor, session_id)


@router.post("/game/parking-attempts", response_model=ParkingAttemptOut)
def post_parking_attempt(body: ParkingAttemptCreate, db: Session = Depends(get_db), actor=Depends(require_roles("learner"))):
    return parking.save_attempt(db, actor, body)
