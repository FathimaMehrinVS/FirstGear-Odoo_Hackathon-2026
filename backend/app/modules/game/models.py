from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, JSON, SmallInteger, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class PracticeQuestion(Base):
    __tablename__ = "practice_questions"
    __table_args__ = (
        CheckConstraint("correct_index >= 0", name="ck_practice_questions_correct_index"),
        CheckConstraint("vehicle_type IN ('car','two_wheeler','both')", name="ck_practice_questions_vehicle"),
        CheckConstraint("level IN ('city','expressway','ghat')", name="ck_practice_questions_level"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    correct_index: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    category: Mapped[str | None] = mapped_column(String(30))
    vehicle_type: Mapped[str] = mapped_column(String(12), nullable=False, default="both", server_default="both")
    level: Mapped[str] = mapped_column(String(12), nullable=False, default="city", server_default="city")
    sign_code: Mapped[str | None] = mapped_column(String(30))
    explanation: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")


class GameSession(Base):
    __tablename__ = "game_sessions"
    __table_args__ = (
        CheckConstraint("vehicle_type IN ('car','two_wheeler')", name="ck_game_sessions_vehicle"),
        CheckConstraint("level IN ('city','expressway','ghat')", name="ck_game_sessions_level"),
        CheckConstraint("status IN ('playing','finished','game_over')", name="ck_game_sessions_status"),
        CheckConstraint("score >= 0 AND lives >= 0", name="ck_game_sessions_score_lives"),
        Index("ix_game_sessions_learner_started", "learner_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id", ondelete="RESTRICT"), nullable=False, index=True)
    vehicle_type: Mapped[str] = mapped_column(String(12), nullable=False)
    level: Mapped[str] = mapped_column(String(12), nullable=False)
    question_ids: Mapped[list[int]] = mapped_column(JSONB, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    wrong_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    lives: Mapped[int] = mapped_column(Integer, nullable=False, default=3, server_default="3")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="playing", server_default="playing")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GameAnswer(Base):
    __tablename__ = "game_answers"
    __table_args__ = (
        UniqueConstraint("session_id", "question_id", name="uq_game_answers_session_question"),
        CheckConstraint("points >= -5", name="ck_game_answers_points"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("game_sessions.id", ondelete="RESTRICT"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("practice_questions.id", ondelete="RESTRICT"), nullable=False)
    chosen_index: Mapped[int | None] = mapped_column(SmallInteger)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class GameCheckpointEvent(Base):
    __tablename__ = "game_checkpoint_events"
    __table_args__ = (
        UniqueConstraint("session_id", "checkpoint_code", name="uq_game_checkpoint_session_code"),
        CheckConstraint("checkpoint_code IN ('speed','stop')", name="ck_game_checkpoint_code"),
        CheckConstraint("speed_kmh >= 0 AND speed_kmh <= 200", name="ck_game_checkpoint_speed"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("game_sessions.id", ondelete="RESTRICT"), nullable=False, index=True)
    checkpoint_code: Mapped[str] = mapped_column(String(12), nullable=False)
    speed_kmh: Mapped[float] = mapped_column(Float, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ParkingAttempt(Base):
    __tablename__ = "parking_attempts"
    __table_args__ = (
        UniqueConstraint("learner_id", "attempt_key", name="uq_parking_attempt_key"),
        CheckConstraint("score >= 0 AND score <= 100", name="ck_parking_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id", ondelete="RESTRICT"), nullable=False, index=True)
    attempt_key: Mapped[str] = mapped_column(String(36), nullable=False)
    telemetry: Mapped[dict] = mapped_column(JSON, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
