"""Evaluations router — run evals, list results, check drift, track progress."""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlmodel import Session, select

from backend.app.config import settings
from backend.app.database import engine, get_session
from backend.app.deps.auth import get_current_user
from backend.app.deps.rbac import require_role
from backend.app.models.user import User
from backend.app.models.service import Service
from backend.app.models.eval_result import EvalResult, EvalResultRead
from backend.app.models.eval_run import EvalRun, EvalRunRead, EvalQuestionResult
from backend.app.llm.client import check_health
from backend.app.services.eval_harness import (
    run_evaluation_incremental, QUICK_EVAL_INDICES, load_golden_qa, POLICY_PROMPTS_COUNT,
)

router = APIRouter(prefix="/api/services/{service_id}/evaluations", tags=["evaluations"])


@router.get("/", response_model=list[EvalResultRead])
def list_evaluations(
    service_id: int,
    limit: int = Query(default=50, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List evaluation results for a service (M5: pagination)."""
    results = session.exec(
        select(EvalResult)
        .where(EvalResult.service_id == service_id)
        .order_by(EvalResult.timestamp.desc())  # type: ignore[union-attr]
        .offset(offset)
        .limit(limit)
    ).all()
    return results


def _run_eval_background(
    run_id: int,
    model: str | None,
    skip_indices: set[int] | None = None,
    question_indices: list[int] | None = None,
) -> None:
    """Wrapper for background task — catches exceptions and marks run as failed."""
    try:
        run_evaluation_incremental(
            run_id=run_id, model=model,
            skip_indices=skip_indices, question_indices=question_indices,
        )
    except Exception as e:
        with Session(engine) as session:
            run = session.get(EvalRun, run_id)
            if run and run.status not in ("completed", "cancelled"):
                run.status = "failed"
                run.error_message = str(e)[:500]
                session.commit()


@router.post("/run", status_code=202)
def run_evaluation(
    service_id: int,
    background_tasks: BackgroundTasks,
    mode: str = Query(default="full", pattern="^(full|quick)$"),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    """Launch evaluation in background. Returns 202 with run_id for polling.

    Args:
        mode: "full" (all questions) or "quick" (7 representative questions for demo).
    """
    service = session.get(Service, service_id)
    if not service or service.is_deleted:
        raise HTTPException(status_code=404, detail="Service not found")

    # Pre-flight: verify LLM is reachable before queuing work
    health = check_health(model=service.model_name)
    if not health["healthy"]:
        raise HTTPException(status_code=503, detail=f"LLM unavailable: {health['detail']}")

    # Prevent duplicate runs
    active = session.exec(
        select(EvalRun)
        .where(EvalRun.service_id == service_id)
        .where(EvalRun.status.in_(["pending", "running"]))  # type: ignore[union-attr]
    ).first()
    if active:
        raise HTTPException(status_code=409, detail="Evaluation already in progress")

    question_indices = QUICK_EVAL_INDICES if mode == "quick" else None
    full_total = len(load_golden_qa()) + POLICY_PROMPTS_COUNT

    run = EvalRun(
        service_id=service_id,
        status="pending",
        triggered_by="manual",
        mode=mode,
        total_questions=len(question_indices) if question_indices else full_total,
        question_indices_json=json.dumps(question_indices) if question_indices else None,
        started_at=datetime.now(timezone.utc),
    )
    session.add(run)
    session.commit()
    session.refresh(run)

    background_tasks.add_task(
        _run_eval_background, run.id, service.model_name,
        question_indices=question_indices,
    )
    return {"run_id": run.id, "status": "pending", "mode": mode}


@router.get("/runs/active", response_model=EvalRunRead | None)
def get_active_run(
    service_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get the currently active evaluation run for a service, if any."""
    run = session.exec(
        select(EvalRun)
        .where(EvalRun.service_id == service_id)
        .where(EvalRun.status.in_(["pending", "running"]))  # type: ignore[union-attr]
    ).first()
    return run


@router.get("/runs/compare")
def compare_runs(
    service_id: int,
    run_a: int = Query(...),
    run_b: int = Query(...),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Compare two evaluation runs question-by-question."""
    run_a_obj = session.get(EvalRun, run_a)
    run_b_obj = session.get(EvalRun, run_b)

    if not run_a_obj or run_a_obj.service_id != service_id:
        raise HTTPException(status_code=404, detail=f"Run {run_a} not found")
    if not run_b_obj or run_b_obj.service_id != service_id:
        raise HTTPException(status_code=404, detail=f"Run {run_b} not found")

    results_a = session.exec(
        select(EvalQuestionResult)
        .where(EvalQuestionResult.run_id == run_a)
        .order_by(EvalQuestionResult.question_index)
    ).all()
    results_b = session.exec(
        select(EvalQuestionResult)
        .where(EvalQuestionResult.run_id == run_b)
        .order_by(EvalQuestionResult.question_index)
    ).all()

    # Index by question_index for alignment
    a_map = {r.question_index: r for r in results_a}
    b_map = {r.question_index: r for r in results_b}
    all_indices = sorted(set(a_map.keys()) | set(b_map.keys()))

    def fmt(r):
        if not r:
            return None
        return {
            "score": r.score,
            "is_error": r.is_error,
            "actual_response": r.actual_response[:200] if r.actual_response else None,
            "response_time_ms": r.response_time_ms,
            "scoring_method": r.scoring_method,
            "judge_reason": r.judge_reason,
        }

    comparison = []
    for idx in all_indices:
        ra = a_map.get(idx)
        rb = b_map.get(idx)
        comparison.append({
            "question_index": idx,
            "phase": (ra or rb).phase if (ra or rb) else "unknown",
            "question_text": (ra or rb).question_text if (ra or rb) else "",
            "run_a": fmt(ra),
            "run_b": fmt(rb),
            "score_delta": round((rb.score if rb else 0) - (ra.score if ra else 0), 2),
        })

    return {
        "run_a": {"id": run_a, "factuality_score": run_a_obj.factuality_score, "policy_score": run_a_obj.policy_score, "completed_at": run_a_obj.completed_at.isoformat() if run_a_obj.completed_at else None},
        "run_b": {"id": run_b, "factuality_score": run_b_obj.factuality_score, "policy_score": run_b_obj.policy_score, "completed_at": run_b_obj.completed_at.isoformat() if run_b_obj.completed_at else None},
        "questions": comparison,
    }


@router.get("/history")
def get_eval_history(
    service_id: int,
    limit: int = Query(default=20, le=50),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get evaluation score history for charting (last N completed full runs).

    Only includes mode='full' runs to avoid mixing incomparable scores.
    """
    runs = session.exec(
        select(EvalRun)
        .where(EvalRun.service_id == service_id)
        .where(EvalRun.status == "completed")
        .where(EvalRun.mode == "full")
        .order_by(EvalRun.completed_at.desc())
        .limit(limit)
    ).all()

    # Return in chronological order (oldest first) for charting
    runs.reverse()

    return [
        {
            "run_id": r.id,
            "factuality_score": r.factuality_score,
            "policy_score": r.policy_score,
            "error_count": r.error_count,
            "valid_question_count": r.valid_question_count,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "triggered_by": r.triggered_by,
            "mode": r.mode,
        }
        for r in runs
    ]


@router.get("/runs/{run_id}/questions")
def get_run_questions(
    service_id: int,
    run_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get all question results for an evaluation run."""
    run = session.get(EvalRun, run_id)
    if not run or run.service_id != service_id:
        raise HTTPException(status_code=404, detail="Run not found")

    results = session.exec(
        select(EvalQuestionResult)
        .where(EvalQuestionResult.run_id == run_id)
        .order_by(EvalQuestionResult.question_index)
    ).all()

    return [
        {
            "question_index": r.question_index,
            "phase": r.phase,
            "question_text": r.question_text,
            "expected_answer": r.expected_answer,
            "actual_response": r.actual_response,
            "score": r.score,
            "is_error": r.is_error,
            "error_type": r.error_type,
            "retry_count": r.retry_count,
            "pii_detected": r.pii_detected,
            "response_time_ms": r.response_time_ms,
            "scoring_method": r.scoring_method,
            "judge_reason": r.judge_reason,
            "judge_details": json.loads(r.judge_details_json) if r.judge_details_json else None,
            "judge_confidence": r.judge_confidence,
            "policy_category": r.policy_category,
            "golden_quality_flag": r.golden_quality_flag,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in results
    ]


@router.get("/runs/{run_id}/status", response_model=EvalRunRead)
def get_run_status(
    service_id: int,
    run_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Poll evaluation run progress."""
    run = session.get(EvalRun, run_id)
    if not run or run.service_id != service_id:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.post("/runs/{run_id}/cancel")
def cancel_run(
    service_id: int,
    run_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    """Cancel an in-progress evaluation run."""
    run = session.get(EvalRun, run_id)
    if not run or run.service_id != service_id:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status not in ("pending", "running"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel run with status '{run.status}'")

    run.status = "cancelled"
    session.commit()
    return {"run_id": run_id, "status": "cancelled"}


@router.post("/runs/{run_id}/resume", status_code=202)
def resume_run(
    service_id: int,
    run_id: int,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_role(["admin", "maintainer"])),
):
    """Resume an interrupted or cancelled evaluation run."""
    run = session.get(EvalRun, run_id)
    if not run or run.service_id != service_id:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status in ("running", "pending"):
        raise HTTPException(status_code=409, detail="Run is already in progress")
    if run.status == "completed":
        raise HTTPException(status_code=400, detail="Run already completed")

    # Find already-completed question indices
    existing = session.exec(
        select(EvalQuestionResult.question_index)
        .where(EvalQuestionResult.run_id == run_id)
    ).all()
    skip_indices = set(existing)

    full_total = len(load_golden_qa()) + POLICY_PROMPTS_COUNT
    if len(skip_indices) >= (run.total_questions or full_total):
        raise HTTPException(status_code=400, detail="All questions already completed")

    service = session.get(Service, service_id)
    model = service.model_name if service else None

    # Pre-flight: verify LLM is reachable before resuming
    health = check_health(model=model)
    if not health["healthy"]:
        raise HTTPException(status_code=503, detail=f"LLM unavailable: {health['detail']}")

    # Restore question_indices for quick eval runs
    question_indices = None
    if run.question_indices_json:
        question_indices = json.loads(run.question_indices_json)

    run.status = "pending"
    run.error_message = None
    session.commit()

    # Both question_indices and skip_indices can coexist:
    # question_indices defines the subset, skip_indices skips completed ones within it
    background_tasks.add_task(
        _run_eval_background, run.id, model,
        skip_indices=skip_indices,
        question_indices=question_indices,
    )
    return {"run_id": run_id, "status": "resuming", "skipping": len(skip_indices)}


@router.get("/runs", response_model=list[EvalRunRead])
def list_runs(
    service_id: int,
    limit: int = Query(default=10, le=50),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List recent evaluation runs for a service."""
    runs = session.exec(
        select(EvalRun)
        .where(EvalRun.service_id == service_id)
        .order_by(EvalRun.created_at.desc())  # type: ignore[union-attr]
        .limit(limit)
    ).all()
    return runs


@router.get("/drift")
def get_drift_status(
    service_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get current drift status for a service based on latest eval."""
    latest = session.exec(
        select(EvalResult)
        .where(EvalResult.service_id == service_id)
        .order_by(EvalResult.timestamp.desc())  # type: ignore[union-attr]
    ).first()

    if not latest:
        return {"drift_detected": False, "last_eval": None, "message": "No evaluations yet"}

    return {
        "drift_detected": latest.drift_flag,
        "last_eval": {
            "id": latest.id,
            "eval_type": latest.eval_type,
            "score": latest.score,
            "timestamp": latest.timestamp.isoformat(),
        },
        "threshold": settings.EVAL_DRIFT_THRESHOLD,
    }
