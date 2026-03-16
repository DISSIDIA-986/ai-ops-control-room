"""Background tasks — telemetry generation and scheduled evaluation.

M1: Uses Session(engine) directly, not Depends.
"""

import logging
import random
from datetime import datetime, timezone

from sqlmodel import Session, select

from backend.app.database import engine
from backend.app.llm.client import check_health
from backend.app.models.service import Service
from backend.app.models.eval_run import EvalRun
from backend.app.services.telemetry import generate_metrics
from backend.app.services.eval_harness import run_evaluation_incremental

logger = logging.getLogger(__name__)


def generate_telemetry():
    """Generate simulated metrics for all active services. Runs every 60s."""
    with Session(engine) as session:
        services = session.exec(
            select(Service).where(Service.status == "active", Service.is_deleted == False)  # noqa: E712
        ).all()

        for service in services:
            inject_drift = random.random() < 0.05  # 5% chance
            metric = generate_metrics(service.id, session, inject_drift=inject_drift)
            session.add(metric)

        session.commit()


def run_scheduled_eval():
    """Run incremental evaluation on all active services. Runs every 4 hours."""
    # Pre-flight: skip entire cycle if LLM is unavailable
    health = check_health()
    if not health["healthy"]:
        logger.warning("Scheduled eval skipped — LLM unavailable: %s", health["detail"])
        return

    with Session(engine) as session:
        services = session.exec(
            select(Service).where(Service.status == "active", Service.is_deleted == False)  # noqa: E712
        ).all()

    for service in services:
        try:
            with Session(engine) as session:
                # Skip if there's already an active run for this service
                active = session.exec(
                    select(EvalRun)
                    .where(EvalRun.service_id == service.id)
                    .where(EvalRun.status.in_(["pending", "running"]))  # type: ignore[union-attr]
                ).first()
                if active:
                    continue

                run = EvalRun(
                    service_id=service.id,
                    status="pending",
                    triggered_by="scheduled",
                    started_at=datetime.now(timezone.utc),
                )
                session.add(run)
                session.commit()
                session.refresh(run)
                run_id = run.id

            run_evaluation_incremental(run_id=run_id, model=service.model_name)
        except Exception as e:
            logger.error("Scheduled eval failed for service %s: %s", service.name, e)
            # Mark run as failed
            try:
                with Session(engine) as session:
                    run = session.get(EvalRun, run_id)
                    if run and run.status not in ("completed", "cancelled"):
                        run.status = "failed"
                        run.error_message = str(e)[:500]
                        session.commit()
            except Exception:
                pass
