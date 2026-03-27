"""Background tasks — telemetry generation and scheduled evaluation.

M1: Uses Session(engine) directly, not Depends.
"""

import logging
import random
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select

from backend.app.database import engine
from backend.app.llm.client import check_health
from backend.app.models.service import Service
from backend.app.models.eval_run import EvalRun, EvalQuestionResult
from backend.app.services.telemetry import generate_metrics
from backend.app.services.eval_harness import run_evaluation_incremental, load_golden_qa, POLICY_PROMPTS_COUNT

logger = logging.getLogger(__name__)

# Runs stuck in "running" for longer than this are considered stale
STALE_RUN_THRESHOLD = timedelta(hours=1)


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


def _cleanup_stale_runs() -> None:
    """Mark stale 'running' or 'pending' runs as failed."""
    cutoff = datetime.now(timezone.utc) - STALE_RUN_THRESHOLD
    with Session(engine) as session:
        stale_runs = session.exec(
            select(EvalRun)
            .where(EvalRun.status.in_(["running", "pending"]))  # type: ignore[union-attr]
            .where(EvalRun.created_at < cutoff)  # type: ignore[operator]
        ).all()

        for run in stale_runs:
            logger.warning(
                "Marking stale run %d as failed (created %s, status was '%s')",
                run.id, run.created_at, run.status,
            )
            run.status = "failed"
            run.error_message = "Marked as failed: run was stale (exceeded 1 hour)"

        if stale_runs:
            session.commit()


def _find_resumable_run(service_id: int, session: Session) -> EvalRun | None:
    """Find the most recent failed/cancelled run that can be resumed."""
    run = session.exec(
        select(EvalRun)
        .where(EvalRun.service_id == service_id)
        .where(EvalRun.status.in_(["failed", "cancelled"]))  # type: ignore[union-attr]
        .order_by(EvalRun.created_at.desc())  # type: ignore[union-attr]
    ).first()

    if not run:
        return None

    # Cap resume attempts to prevent infinite retry loops
    MAX_RESUME_ATTEMPTS = 2
    if run.resume_count >= MAX_RESUME_ATTEMPTS:
        return None

    # Only resume if it has some completed questions but not all
    completed = session.exec(
        select(EvalQuestionResult.question_index)
        .where(EvalQuestionResult.run_id == run.id)
    ).all()

    total = run.total_questions or (len(load_golden_qa()) + POLICY_PROMPTS_COUNT)
    if 0 < len(completed) < total:
        return run

    return None


def run_scheduled_eval():
    """Run incremental evaluation on all active services. Runs every 4 hours.

    Improvements over original:
    - Cleans up stale runs before starting
    - Attempts to resume failed runs before creating new ones
    - Pre-flight health check for entire cycle
    """
    # Clean up stale runs first
    _cleanup_stale_runs()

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

                # Try to resume a failed run before creating a new one
                resumable = _find_resumable_run(service.id, session)
                if resumable:
                    existing = session.exec(
                        select(EvalQuestionResult.question_index)
                        .where(EvalQuestionResult.run_id == resumable.id)
                    ).all()
                    skip_indices = set(existing)

                    # Restore question_indices for quick eval runs
                    question_indices = None
                    if resumable.question_indices_json:
                        import json
                        question_indices = json.loads(resumable.question_indices_json)

                    resumable.status = "pending"
                    resumable.error_message = None
                    resumable.resume_count = (resumable.resume_count or 0) + 1
                    session.commit()
                    run_id = resumable.id
                    logger.info(
                        "Resuming run %d for service %s (mode=%s, skipping %d questions)",
                        run_id, service.name, resumable.mode, len(skip_indices),
                    )
                    run_evaluation_incremental(
                        run_id=run_id, model=service.model_name,
                        skip_indices=skip_indices,
                        question_indices=question_indices,
                    )
                    continue

                # No resumable run — start fresh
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
