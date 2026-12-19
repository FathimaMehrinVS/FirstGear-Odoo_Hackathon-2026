from datetime import datetime
from uuid import UUID
from typing import Literal
from pydantic import BaseModel, Field

VehicleType = Literal["car", "two_wheeler"]
GameLevel = Literal["city", "expressway", "ghat"]


class GameStart(BaseModel):
    vehicle_type: VehicleType
    level: GameLevel = "city"


class GameBriefingOut(BaseModel):
    mode: Literal["groq", "rules"]
    coach_message: str = Field(min_length=1, max_length=240)


class GameSessionOut(BaseModel):
    id: int
    vehicle_type: VehicleType
    level: GameLevel
    score: int
    lives: int
    status: Literal["playing", "finished", "game_over"]


class GameCheckpointCreate(BaseModel):
    checkpoint: Literal["speed", "stop"]
    speed_kmh: float = Field(ge=0, le=200)


class GameCheckpointOut(BaseModel):
    checkpoint: Literal["speed", "stop"]
    passed: bool
    speed_kmh: float
    explanation: str
    points: int
    score: int
    lives: int
    status: Literal["playing", "finished", "game_over"]


class GameFinishOut(BaseModel):
    session_id: int
    score: int
    correct_count: int
    wrong_count: int
    status: str
    weakest_category: str | None
    ended_at: datetime


class GameStatsOut(BaseModel):
    accuracy_by_category: dict[str, float]
    best_scores: dict[str, int]
    unlocked_levels: list[str]


class LeaderboardEntry(BaseModel):
    rank: int
    first_name: str
    last_initial: str
    score: int


class GameReviewCheck(BaseModel):
    checkpoint: Literal["speed", "stop"]
    passed: bool
    speed_kmh: float
    advice: str


class GameReviewOut(BaseModel):
    mode: Literal["groq", "rules"]
    summary: str = Field(min_length=1, max_length=600)
    checks: list[GameReviewCheck]


class ParkingAttemptCreate(BaseModel):
    attempt_key: UUID
    x: float = Field(ge=-15, le=15, allow_inf_nan=False)
    z: float = Field(ge=-22, le=15, allow_inf_nan=False)
    heading: float = Field(ge=-3.142, le=3.142, allow_inf_nan=False)
    speed_kmh: float = Field(ge=0, le=15, allow_inf_nan=False)
    held_seconds: float = Field(ge=0, le=10, allow_inf_nan=False)
    collisions: int = Field(ge=0, le=10000)
    elapsed_seconds: float = Field(ge=0, le=86400, allow_inf_nan=False)


class ParkingAttemptOut(BaseModel):
    id: int
    score: int
    passed: bool
    collisions: int
    elapsed_seconds: float
    advice: str
