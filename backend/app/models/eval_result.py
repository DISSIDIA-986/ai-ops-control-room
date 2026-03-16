from datetime import datetime, timezone

from sqlmodel import SQLModel, Field


class EvalResult(SQLModel, table=True):
    __tablename__ = "eval_results"

    id: int | None = Field(default=None, primary_key=True)
    service_id: int = Field(foreign_key="services.id")
    eval_type: str = Field(max_length=50)  # factuality | policy_adherence
    score: float  # 0.0 - 1.0
    details_json: str | None = None  # JSON string of per-question results
    drift_flag: bool = Field(default=False)
    triggered_by: str = Field(max_length=20, default="manual")  # manual | scheduled
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EvalResultRead(SQLModel):
    id: int
    service_id: int
    eval_type: str
    score: float
    details_json: str | None
    drift_flag: bool
    triggered_by: str
    timestamp: datetime
