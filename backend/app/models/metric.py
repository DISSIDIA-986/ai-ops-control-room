from datetime import datetime, timezone

from sqlmodel import SQLModel, Field, Index


class Metric(SQLModel, table=True):
    __tablename__ = "metrics"
    __table_args__ = (
        Index("ix_metrics_service_timestamp", "service_id", "timestamp"),
    )

    id: int | None = Field(default=None, primary_key=True)
    service_id: int = Field(foreign_key="services.id")
    latency_ms: float
    error_rate: float  # 0.0 - 1.0
    quality_score: float  # 0.0 - 1.0
    containment_rate: float = Field(default=0.85)  # M6: 4th metric
    request_count: int
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MetricRead(SQLModel):
    id: int
    service_id: int
    latency_ms: float
    error_rate: float
    quality_score: float
    containment_rate: float
    request_count: int
    timestamp: datetime
