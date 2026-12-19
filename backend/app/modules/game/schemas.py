from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

VehicleType = Literal["car", "two_wheeler"]
GameLevel = Literal["city", "expressway", "ghat"]


class GameStart(BaseModel):
    vehicle_type: VehicleType
    level: GameLevel = "city"


class GameBriefingOut(BaseModel):
    mode: Literal["groq", "rules"]
    coach_message: str = Field(min_length=1, max_length=240)


class GameQuestionOut(BaseModel):
    id: int
    question: str
    options: list[str]
    category: str | None
    sign_code: str | None


class GameSessionOut(BaseModel):
    id: int
    vehicle_type: VehicleType
    level: GameLevel
    questions: list[GameQuestionOut]
    score: int
    lives: int
    status: Literal["playing", "finished", "game_over"]


class GameAnswerCreate(BaseModel):
    question_id: int
    chosen_index: int | None = Field(default=None, ge=0)


class GameAnswerOut(BaseModel):
    is_correct: bool
    correct_index: int
    explanation: str
    points: int
    score: int
    streak: int
    lives: int
    status: str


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
