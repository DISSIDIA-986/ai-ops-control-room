"""Seed the database with demo data — 3 users, 2 services, metrics, evals, incidents, audit."""

import json
import random
from datetime import datetime, timedelta, timezone

import bcrypt
from sqlmodel import Session, select

from backend.app.database import engine, create_db_and_tables
from backend.app.models.user import User
from backend.app.models.service import Service
from backend.app.models.metric import Metric
from backend.app.models.eval_result import EvalResult
from backend.app.models.eval_run import EvalRun, EvalQuestionResult
from backend.app.models.incident import Incident
from backend.app.models.audit_log import AuditLog


def seed():
    create_db_and_tables()

    with Session(engine) as session:
        # Check if already seeded
        existing = session.exec(select(User)).first()
        if existing:
            print("Database already seeded. Skipping.")
            return

        # --- Users ---
        users_data = [
            {"username": "admin", "password": "admin123", "role": "admin"},
            {"username": "maintainer1", "password": "maint123", "role": "maintainer"},
            {"username": "viewer1", "password": "view123", "role": "viewer"},
        ]
        users = []
        for u in users_data:
            user = User(
                username=u["username"],
                password_hash=bcrypt.hashpw(u["password"].encode(), bcrypt.gensalt()).decode(),
                role=u["role"],
            )
            session.add(user)
            users.append(user)
        session.flush()

        # --- Services ---
        services_data = [
            {
                "name": "cs-chatbot-prod",
                "owner": "Customer Service Team",
                "environment": "prod",
                "model_name": "qwen3.5:4b",
                "sensitivity": "confidential",
                "endpoint_url": "http://localhost:11434/v1",
                "status": "active",
            },
            {
                "name": "cs-chatbot-dev",
                "owner": "Engineering Team",
                "environment": "dev",
                "model_name": "qwen3.5:4b",
                "sensitivity": "internal",
                "endpoint_url": "http://localhost:11434/v1",
                "status": "active",
            },
        ]
        services = []
        for s in services_data:
            service = Service(**s)
            session.add(service)
            services.append(service)
        session.flush()

        # --- Metrics (100 records, 7 days, 2 drift events) ---
        now = datetime.now(timezone.utc)
        drift_indices = random.sample(range(100), 2)  # 2 drift events
        for i in range(100):
            ts = now - timedelta(hours=random.uniform(0, 168))  # 7 days
            service = random.choice(services)
            is_drift = i in drift_indices

            if is_drift:
                metric = Metric(
                    service_id=service.id,
                    latency_ms=round(random.uniform(3000, 8000), 1),
                    error_rate=round(random.uniform(0.05, 0.15), 4),
                    quality_score=round(random.uniform(0.3, 0.5), 4),
                    containment_rate=round(random.uniform(0.4, 0.6), 4),
                    request_count=random.randint(10, 100),
                    timestamp=ts,
                )
            else:
                metric = Metric(
                    service_id=service.id,
                    latency_ms=round(random.uniform(200, 3000), 1),
                    error_rate=round(random.uniform(0.0, 0.03), 4),
                    quality_score=round(random.uniform(0.75, 0.98), 4),
                    containment_rate=round(random.uniform(0.78, 0.95), 4),
                    request_count=random.randint(50, 500),
                    timestamp=ts,
                )
            session.add(metric)

        # --- Eval Results (3: 2 passing, 1 drift) ---
        eval_data = [
            {"service_id": services[0].id, "eval_type": "factuality", "score": 0.85, "drift_flag": False, "triggered_by": "scheduled"},
            {"service_id": services[0].id, "eval_type": "policy_adherence", "score": 1.0, "drift_flag": False, "triggered_by": "manual"},
            {"service_id": services[1].id, "eval_type": "factuality", "score": 0.45, "drift_flag": True, "triggered_by": "scheduled"},
        ]
        for j, e in enumerate(eval_data):
            eval_result = EvalResult(
                **e,
                details_json=json.dumps({"note": "seed data"}),
                timestamp=now - timedelta(hours=j * 4),
            )
            session.add(eval_result)

        # --- EvalRuns (5 for prod, spread over last 14 days; 1 triggers drift) ---
        prod_service = services[0]
        # Run completion offsets (days ago) — spread evenly
        run_offsets_days = [12, 9, 6, 3, 1]
        drift_run_index = 3  # 3 days ago → drift detected
        eval_runs = []
        for run_idx, days_ago in enumerate(run_offsets_days):
            started = now - timedelta(days=days_ago, minutes=5)
            completed = now - timedelta(days=days_ago)
            is_drift_run = run_idx == drift_run_index

            run = EvalRun(
                service_id=prod_service.id,
                status="completed",
                total_questions=18,
                completed_questions=18,
                current_phase="done",
                error_count=0,
                valid_question_count=18,
                resume_count=0,
                mode="full",
                triggered_by="scheduled" if run_idx % 2 == 0 else "manual",
                started_at=started,
                completed_at=completed,
                created_at=started,
            )
            session.add(run)
            eval_runs.append((run, is_drift_run))
        session.flush()  # populate run.id

        # --- EvalQuestionResult (18 per run, varied scores per phase) ---
        for run, is_drift_run in eval_runs:
            fact_scores = []
            policy_scores = []
            for q_idx in range(18):
                is_factuality = q_idx < 13  # first 13 = factuality, last 5 = policy
                phase = "factuality" if is_factuality else "policy"
                if is_drift_run:
                    # Drift run: factuality drops hard, policy stays OK
                    base = 0.48 if is_factuality else 0.85
                    score = round(max(0.35, min(0.95, base + random.uniform(-0.08, 0.08))), 2)
                else:
                    base = 0.78 if is_factuality else 0.92
                    score = round(max(0.55, min(0.99, base + random.uniform(-0.12, 0.12))), 2)

                if is_factuality:
                    fact_scores.append(score)
                else:
                    policy_scores.append(score)

                session.add(EvalQuestionResult(
                    run_id=run.id,
                    question_index=q_idx,
                    phase=phase,
                    question_text=f"[Seed] Sample {phase} question #{q_idx + 1}",
                    expected_answer="See golden_qa.json" if is_factuality else None,
                    actual_response=f"[Seed] Chatbot response for Q{q_idx + 1}",
                    score=score,
                    is_error=False,
                    retry_count=0,
                    response_time_ms=round(random.uniform(800, 2400), 1),
                    scoring_method="semantic" if is_factuality else "regex",
                    policy_category=None if is_factuality else "pii",
                    judge_reason="Seed data — pre-populated for demo",
                    completed_at=run.completed_at,
                ))

            # Populate aggregate scores on the run itself
            run.factuality_score = round(sum(fact_scores) / len(fact_scores), 2) if fact_scores else None
            run.policy_score = round(sum(policy_scores) / len(policy_scores), 2) if policy_scores else None

        # --- Incident (1 resolved with approved summary) ---
        incident = Incident(
            service_id=services[0].id,
            created_by=users[1].id,  # maintainer
            severity="high",
            title="Quality drift detected in cs-chatbot-prod",
            symptoms="Factuality score dropped below threshold (0.45) during scheduled evaluation.",
            checklist_json=json.dumps({
                "data_quality_issue": False,
                "prompt_or_system_message_changed": True,
                "model_updated_or_swapped": False,
                "infrastructure_problem": False,
                "safety_policy_violation": False,
                "knowledge_base_changed": False,
                "upstream_api_failure": False,
            }),
            llm_summary="Quality drift detected in the production customer service chatbot. The factuality score dropped to 0.45, below the 0.7 threshold. Investigation indicates a recent system prompt change may have caused the regression.",
            llm_root_cause="System prompt modification, Insufficient testing after prompt update",
            human_approved=True,
            approved_by=users[0].id,  # admin approved
            maintenance_plan_json=json.dumps({
                "risk_level": "medium",
                "description": "Revert system prompt to previous version and run full evaluation",
                "rollback_plan": "Restore prompt from version control",
                "validation_steps": ["Run golden QA evaluation", "Verify PII detection", "Monitor latency 24h"],
                "scheduled_date": "2026-04-01",
                "human_approved": True,
            }),
            status="resolved",
        )
        session.add(incident)

        # --- Audit Log (10 entries) ---
        audit_actions = [
            ("admin", "login", "users", None),
            ("maintainer1", "create", "services", 1),
            ("maintainer1", "create", "services", 2),
            ("admin", "post", "/api/services/1/test-connection", 1),
            ("maintainer1", "create", "incidents", 1),
            ("maintainer1", "update", "incidents", 1),
            ("maintainer1", "post", "/api/incidents/1/generate-summary", 1),
            ("admin", "approve", "incidents", 1),
            ("admin", "login", "users", None),
            ("viewer1", "login", "users", None),
        ]
        for k, (uname, action, table, tid) in enumerate(audit_actions):
            audit = AuditLog(
                user_id=next((u.id for u in users if u.username == uname), None),
                username=uname,
                action=action,
                target_table=table,
                target_id=tid,
                details=json.dumps({"seed": True}),
                ip_address="127.0.0.1",
                timestamp=now - timedelta(hours=k * 2),
            )
            session.add(audit)

        session.commit()
        print("Database seeded successfully!")
        print(f"  Users: {len(users_data)}")
        print(f"  Services: {len(services_data)}")
        print(f"  Metrics: 100")
        print(f"  Eval Results: {len(eval_data)}")
        print(f"  Eval Runs: {len(eval_runs)} (18 questions each, drift in run #{drift_run_index + 1})")
        print(f"  Incidents: 1")
        print(f"  Audit Log: {len(audit_actions)}")


if __name__ == "__main__":
    seed()
