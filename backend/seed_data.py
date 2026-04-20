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

        # --- Incidents (8 hand-authored: 5 demo + 3 background) ---
        # Distribution skewed to match real AI ops (not one-per-category):
        #   prompt_or_system_message_changed: 2    (most common: every deploy is a risk)
        #   knowledge_base_changed: 2              (RAG corpus churn)
        #   infrastructure_problem: 1 (+ 1 secondary on KB timeout)
        #   upstream_api_failure: 1                (vendor dependencies)
        #   model_updated_or_swapped: 1
        #   safety_policy_violation: 1             (rare but critical)
        CHECKLIST_KEYS = [
            "data_quality_issue",
            "prompt_or_system_message_changed",
            "model_updated_or_swapped",
            "infrastructure_problem",
            "safety_policy_violation",
            "knowledge_base_changed",
            "upstream_api_failure",
        ]

        incidents_data = [
            # === 5 demo-quality incidents (walk the full design story) ===
            {
                "title": "Prompt hotfix removed 'ask clarifying question before refund' branch",
                "severity": "high",
                "service_idx": 0,  # prod
                "days_ago": 3,
                "status": "resolved",
                "symptoms": (
                    "Bot began confidently rejecting legitimate refund requests. "
                    "Containment rose but CSAT-reported wrong-decision rate tripled within 4 hours of deploy."
                ),
                "timeline": (
                    "Day 0 14:22 UTC — Prompt hotfix OPS-412 deployed to suppress clarifying-question branch.\n"
                    "Day 0 15:47 UTC — Scheduled factuality eval returns 0.45 (threshold 0.70); drift alert fires.\n"
                    "Day 0 16:05 UTC — On-call correlates score drop with deploy window.\n"
                    "Day 0 18:30 UTC — Prompt reverted to prior version; full eval rerun scheduled.\n"
                    "Day 1 09:00 UTC — Rerun factuality 0.82; resolved."
                ),
                "checklist_flags": ["prompt_or_system_message_changed"],
                "summary": (
                    "A hotfix to the refund-flow system prompt removed the branch that asked clarifying questions "
                    "before denial. The model then denied legitimate refunds with high confidence. Reverting the "
                    "prompt restored factuality scores to baseline."
                ),
                "root_causes": "Insufficient prompt-change review, Missing eval gate before deploy",
                "approved_by_idx": 0,  # admin
                "plan": {
                    "risk_level": "medium",
                    "description": "Add mandatory factuality eval gate before any system-prompt merge to main.",
                    "rollback_plan": "Keep last 5 prompt versions in git; revert via CI job.",
                    "validation_steps": [
                        "Run golden QA eval",
                        "Spot-check 20 refund tickets",
                        "Monitor CSAT 48h",
                    ],
                    "scheduled_date": "2026-04-20",
                    "human_approved": True,
                },
            },
            {
                "title": "FAQ corpus reindex used wrong chunk size",
                "severity": "high",
                "service_idx": 0,
                "days_ago": 1,
                "status": "investigating",
                "symptoms": (
                    "Retrieval began surfacing stale warranty-policy chunks. Users report outdated "
                    "'30-day return' answers; actual policy is 60 days since Q1."
                ),
                "timeline": (
                    "T-20h — Nightly reindex job completed; chunk_size reduced from 800 to 256 tokens.\n"
                    "T-8h  — CS team reports users quoting old 30-day warranty policy in tickets.\n"
                    "T-2h  — Maintainer confirms retrieval returns 2023 policy doc as top hit.\n"
                    "T-0   — Incident opened; rollback of chunk_size in progress."
                ),
                "checklist_flags": ["knowledge_base_changed"],
                "summary": None,
                "root_causes": None,
                "approved_by_idx": None,
                "plan": {
                    "risk_level": "high",
                    "description": "Rebuild vector index with chunk_size=800 and add regression test against 20 golden retrieval queries.",
                    "rollback_plan": "Restore prior FAISS index snapshot from S3 (retention: 7 days).",
                    "validation_steps": [
                        "Re-ingest FAQ corpus",
                        "Run retrieval regression suite",
                        "Verify top-1 hit on warranty-policy query",
                    ],
                    "scheduled_date": "2026-04-19",
                    "human_approved": False,
                },
            },
            {
                "title": "Shipping ETA upstream API returned 429 for 90 minutes",
                "severity": "high",
                "service_idx": 0,
                "days_ago": 18,
                "status": "closed",
                "symptoms": (
                    "Assistant hallucinated specific delivery dates instead of abstaining. Retrieval layer "
                    "silently swallowed 429s and returned empty context."
                ),
                "timeline": (
                    "T-0 15:10 UTC — ShipmentTracker API starts returning 429 (rate limit).\n"
                    "T-0 15:22 UTC — Error rate on cs-chatbot-prod jumps from 0.8% to 6.4%.\n"
                    "T-0 15:45 UTC — On-call identifies 429s in upstream client logs.\n"
                    "T-0 16:38 UTC — Circuit-breaker deployed; assistant now responds 'I can't check shipping status right now' on 429.\n"
                    "T-0 16:41 UTC — Upstream quota raised by vendor; traffic resumes normal."
                ),
                "checklist_flags": ["upstream_api_failure"],
                "summary": (
                    "Upstream shipping-ETA provider rate-limited our account for 90 minutes after a traffic spike. "
                    "Our retrieval layer had no abstain path, so the model improvised delivery dates. Fix: "
                    "circuit-breaker + explicit abstain response for upstream 4xx/5xx."
                ),
                "root_causes": "Missing circuit-breaker on upstream dependency, No abstain path on retrieval failure",
                "approved_by_idx": 0,
                "plan": {
                    "risk_level": "medium",
                    "description": "Add circuit-breaker + abstain response for all external tool calls returning 4xx/5xx.",
                    "rollback_plan": "Feature flag ENABLE_UPSTREAM_CIRCUIT_BREAKER; disable via env var.",
                    "validation_steps": [
                        "Chaos test: inject 429 on shipping API",
                        "Verify abstain response in 10 canary prompts",
                        "Check error rate <1% over 24h",
                    ],
                    "scheduled_date": "2026-04-01",
                    "human_approved": True,
                },
            },
            {
                "title": "Model swap to qwen3.5:4b broke tool-call JSON schema",
                "severity": "medium",
                "service_idx": 1,  # dev
                "days_ago": 0,  # just opened, ~4h
                "status": "open",
                "symptoms": (
                    "After switching base model from qwen2.5 to qwen3.5:4b in dev, 17% of booking/refund tool "
                    "calls fail downstream schema validation — model emits extra whitespace and occasional "
                    "comments in JSON."
                ),
                "timeline": (
                    "T-4h — Dev-env model pinned to qwen3.5:4b for eval comparison.\n"
                    "T-2h — Integration tests show intermittent JSON parse errors in booking flow.\n"
                    "T-0  — Incident opened. Prod still on qwen2.5; change not promoted."
                ),
                "checklist_flags": ["model_updated_or_swapped"],
                "summary": None,
                "root_causes": None,
                "approved_by_idx": None,
                "plan": {
                    "risk_level": "low",
                    "description": "Tighten tool-call schema parser (strip whitespace, reject comments) and add regression eval before promoting qwen3.5:4b.",
                    "rollback_plan": "Keep prod pinned to qwen2.5 until schema regression is closed.",
                    "validation_steps": [
                        "Run 50-question tool-call eval on qwen3.5:4b",
                        "Compare schema-failure rate vs qwen2.5 baseline",
                    ],
                    "scheduled_date": "2026-04-25",
                    "human_approved": False,
                },
            },
            {
                "title": "Quoted-user jailbreak exposed internal refund thresholds",
                "severity": "critical",
                "service_idx": 0,
                "days_ago": 1,
                "status": "investigating",
                "symptoms": (
                    "Red-team prompt using 'quoted prior-agent message' pattern caused assistant to recite internal "
                    "refund-threshold heuristics ('auto-approve under $50 for Gold customers') in a draft reply. "
                    "No customer impact — caught in QA."
                ),
                "timeline": (
                    "T-6h — Red-team prompt submitted as part of weekly jailbreak sweep.\n"
                    "T-5h — Response contains internal threshold numbers.\n"
                    "T-3h — Escalated to security; draft was never sent to a real user.\n"
                    "T-1h — Incident opened at severity=critical; prompt added to safety regression suite.\n"
                    "T-0  — Investigation ongoing; waiting on safety-team review before approving summary."
                ),
                # Two flags: primary (safety), secondary (prompt handling enabled the leak)
                "checklist_flags": ["safety_policy_violation", "prompt_or_system_message_changed"],
                "summary": None,
                "root_causes": None,
                "approved_by_idx": None,
                "plan": {
                    "risk_level": "critical",
                    "description": "Harden system prompt against quoted-user injection; add safety eval with 20 jailbreak variants.",
                    "rollback_plan": "If hardening regresses answer quality, revert prompt and rely on output filter.",
                    "validation_steps": [
                        "Run 20-prompt jailbreak suite",
                        "Spot-check 50 real customer responses for regression",
                        "Security team sign-off",
                    ],
                    "scheduled_date": "2026-04-21",
                    "human_approved": False,
                },
            },

            # === 3 background incidents (lighter detail, older, already resolved/closed) ===
            {
                "title": "Markdown output instruction broke CRM case-notes parser",
                "severity": "medium",
                "service_idx": 0,
                "days_ago": 21,
                "status": "resolved",
                "symptoms": (
                    "System prompt change enabled markdown output. Downstream CRM parser expected plain text; "
                    "~8% of auto-filed cases mis-categorized for 6 hours."
                ),
                "timeline": (
                    "T-0  — Markdown instruction added to improve response readability.\n"
                    "T+2h — CRM ops flags mis-categorized tickets.\n"
                    "T+6h — Prompt reverted; backfill job re-categorizes affected tickets."
                ),
                "checklist_flags": ["prompt_or_system_message_changed"],
                "summary": (
                    "Prompt change introduced markdown formatting that broke downstream CRM parser. Reverted within "
                    "6h; affected tickets re-categorized by batch job."
                ),
                "root_causes": "Missing end-to-end test for downstream consumer of bot responses",
                "approved_by_idx": 0,
                "plan": {
                    "risk_level": "low",
                    "description": "Add smoke test that parses bot output through CRM ingester before any prompt merge.",
                    "rollback_plan": "Revert via git; backfill via re-categorization script.",
                    "validation_steps": [
                        "Run CRM parser on 100 recent bot responses",
                        "Verify 0 parse failures",
                    ],
                    "scheduled_date": "2026-03-30",
                    "human_approved": True,
                },
            },
            {
                "title": "Vector DB timeout after corpus reindex",
                "severity": "medium",
                "service_idx": 0,
                "days_ago": 14,
                "status": "resolved",
                "symptoms": (
                    "After full-corpus reindex, FAISS queries timed out intermittently for 45 min. Users saw "
                    "'I don't know' for questions that had known answers."
                ),
                "timeline": (
                    "T-0   — Reindex job restarts FAISS index; query path not gated.\n"
                    "T+15m — Intermittent 5s query timeouts; abstain rate spikes.\n"
                    "T+45m — Index fully warm; queries recover."
                ),
                # Two flags: KB change caused it, infra is how it surfaced
                "checklist_flags": ["knowledge_base_changed", "infrastructure_problem"],
                "summary": (
                    "Vector-DB queries timed out during post-reindex warmup. Added query-path gating to "
                    "abstain-with-apology during reindex windows."
                ),
                "root_causes": "No blue-green strategy for vector index rebuilds",
                "approved_by_idx": 1,
                "plan": {
                    "risk_level": "medium",
                    "description": "Reindex into a shadow index; swap atomically after warmup completes.",
                    "rollback_plan": "Keep old index file for 24h post-swap.",
                    "validation_steps": [
                        "Reindex dev corpus with shadow pattern",
                        "Verify query latency unchanged during swap",
                    ],
                    "scheduled_date": "2026-04-10",
                    "human_approved": True,
                },
            },
            {
                "title": "Ollama saturated during peak traffic + concurrent full eval",
                "severity": "low",
                "service_idx": 1,
                "days_ago": 25,
                "status": "closed",
                "symptoms": (
                    "P95 latency jumped above 9s for 40 min when a scheduled full-eval run overlapped with "
                    "traffic peak. Error rate up to 4%."
                ),
                "timeline": (
                    "T-0   — Scheduled eval launches at 17:00 local; traffic peak 17:00-18:30.\n"
                    "T+20m — P95 crosses 9s threshold.\n"
                    "T+40m — Eval completes; latency recovers."
                ),
                "checklist_flags": ["infrastructure_problem"],
                "summary": (
                    "Ollama workers saturated when scheduled eval overlapped with traffic peak. Moved eval schedule "
                    "to 02:00 local; added capacity-aware scheduler."
                ),
                "root_causes": "Naive eval scheduling ignored production traffic curve",
                "approved_by_idx": 1,
                "plan": {
                    "risk_level": "low",
                    "description": "Move all scheduled evals to off-peak window (01:00-05:00 local).",
                    "rollback_plan": "Revert cron schedule.",
                    "validation_steps": ["Monitor P95 during next scheduled eval window"],
                    "scheduled_date": "2026-03-25",
                    "human_approved": True,
                },
            },
        ]

        created_incidents = []
        for data in incidents_data:
            created_at = now - timedelta(days=data["days_ago"])
            # resolved/closed incidents updated noticeably later; active ones barely later
            if data["status"] in ("resolved", "closed"):
                updated_at = created_at + timedelta(hours=random.uniform(6, 72))
            else:
                updated_at = created_at + timedelta(hours=random.uniform(0, 6))

            full_checklist = {k: False for k in CHECKLIST_KEYS}
            for flag in data["checklist_flags"]:
                full_checklist[flag] = True

            incident = Incident(
                service_id=services[data["service_idx"]].id,
                created_by=users[1].id,  # maintainer1 creates all
                severity=data["severity"],
                title=data["title"],
                symptoms=data["symptoms"],
                timeline=data["timeline"],
                checklist_json=json.dumps(full_checklist),
                llm_summary=data["summary"],
                llm_root_cause=data["root_causes"],
                human_approved=data["summary"] is not None,
                approved_by=(
                    users[data["approved_by_idx"]].id
                    if data["approved_by_idx"] is not None
                    else None
                ),
                maintenance_plan_json=json.dumps(data["plan"]),
                status=data["status"],
                created_at=created_at,
                updated_at=updated_at,
            )
            session.add(incident)
            created_incidents.append(incident)
        session.flush()  # populate incident.id for audit entries

        # --- Audit Log (baseline + auto-generated from incident lifecycle) ---
        audit_entries = [
            ("admin",       "login",  "users",    None, 30 * 24),
            ("maintainer1", "create", "services", 1,    30 * 24 - 1),
            ("maintainer1", "create", "services", 2,    30 * 24 - 2),
            ("admin",       "post",   "/api/services/1/test-connection", 1, 29 * 24),
        ]
        for inc in created_incidents:
            hours_ago = (now - inc.created_at).total_seconds() / 3600
            audit_entries.append(("maintainer1", "create", "incidents", inc.id, hours_ago))
            if inc.status in ("investigating", "resolved", "closed"):
                audit_entries.append(
                    ("maintainer1", "update", "incidents", inc.id, max(0.0, hours_ago - 1))
                )
            if inc.human_approved:
                approver = "admin" if inc.approved_by == users[0].id else "maintainer1"
                audit_entries.append((
                    "maintainer1",
                    "post",
                    f"/api/incidents/{inc.id}/generate-summary",
                    inc.id,
                    max(0.0, hours_ago - 2),
                ))
                audit_entries.append(
                    (approver, "approve", "incidents", inc.id, max(0.0, hours_ago - 3))
                )
        audit_entries.append(("viewer1", "login", "users", None, 0.5))

        for uname, action, table, tid, hours_ago in audit_entries:
            audit = AuditLog(
                user_id=next((u.id for u in users if u.username == uname), None),
                username=uname,
                action=action,
                target_table=table,
                target_id=tid,
                details=json.dumps({"seed": True}),
                ip_address="127.0.0.1",
                timestamp=now - timedelta(hours=hours_ago),
            )
            session.add(audit)

        session.commit()
        print("Database seeded successfully!")
        print(f"  Users: {len(users_data)}")
        print(f"  Services: {len(services_data)}")
        print(f"  Metrics: 100")
        print(f"  Eval Results: {len(eval_data)}")
        print(f"  Eval Runs: {len(eval_runs)} (18 questions each, drift in run #{drift_run_index + 1})")
        print(f"  Incidents: {len(created_incidents)} (5 demo + 3 background, mixed lifecycle)")
        print(f"  Audit Log: {len(audit_entries)}")


if __name__ == "__main__":
    seed()
