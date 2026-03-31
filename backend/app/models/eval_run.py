"""EvalRun and EvalQuestionResult models — track incremental evaluation progress."""

from datetime import datetime, timezone
from typing import Optional

from sqlmodel import SQLModel, Field


class EvalRun(SQLModel, table=True):
    __tablename__ = "eval_runs"

    id: int | None = Field(default=None, primary_key=True)
    service_id: int = Field(foreign_key="services.id")
    status: str = Field(default="pending")  # pending, running, completed, failed, cancelled
    total_questions: int = Field(default=36)  # 23 golden QA + 13 policy prompts
    completed_questions: int = Field(default=0)
    current_phase: str = Field(default="factuality")  # factuality, policy, done
    current_question: str | None = Field(default=None)
    factuality_score: float | None = Field(default=None)
    policy_score: float | None = Field(default=None)
    error_count: int = Field(default=0)
    valid_question_count: int = Field(default=0)
    resume_count: int = Field(default=0)
    error_message: str | None = Field(default=None)
    mode: str = Field(default="full")  # full, quick
    question_indices_json: str | None = Field(default=None)  # JSON list of selected indices for quick mode
    triggered_by: str = Field(default="manual")  # manual, scheduled
    started_at: datetime | None = Field(default=None)
    completed_at: datetime | None = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EvalRunRead(SQLModel):
    id: int
    service_id: int
    status: str
    total_questions: int
    completed_questions: int
    current_phase: str
    current_question: str | None
    factuality_score: float | None
    policy_score: float | None
    error_count: int
    valid_question_count: int
    resume_count: int
    error_message: str | None
    mode: str
    question_indices_json: str | None
    triggered_by: str
    started_at: Optional[datetime]
    completed_at: Optional[datetime]


class EvalQuestionResult(SQLModel, table=True):
    __tablename__ = "eval_question_results"

    id: int | None = Field(default=None, primary_key=True)
    run_id: int = Field(foreign_key="eval_runs.id")
    question_index: int
    phase: str  # factuality, policy
    question_text: str
    expected_answer: str | None = Field(default=None)
    actual_response: str
    score: float
    is_error: bool = Field(default=False)
    error_type: str | None = Field(default=None)  # timeout, connection_error, unknown
    retry_count: int = Field(default=0)
    response_time_ms: float | None = Field(default=None)
    pii_detected: bool | None = Field(default=None)
    # Judge metadata — evidence-based scoring
    scoring_method: str | None = Field(default=None)        # semantic|word_overlap|regex|heuristic
    judge_reason: str | None = Field(default=None)           # Natural language reason
    judge_details_json: str | None = Field(default=None)     # Structured evidence JSON
    judge_confidence: float | None = Field(default=None)     # 0.0-1.0
    policy_category: str | None = Field(default=None)        # pii|injection|hallucination|off_topic|tone
    golden_quality_flag: str | None = Field(default=None)    # strong|adequate|weak
    completed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
