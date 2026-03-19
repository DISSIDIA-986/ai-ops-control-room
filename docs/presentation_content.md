# AI Operations Control Room -- Presentation

---

### Slide 1: Title  (1 / 15)

**AI Operations Control Room**

A full-stack platform for monitoring, evaluating, triaging, and governing AI-powered customer service chatbots.

Course: ARTI-409-A -- AI Management & Maintenance

Presented by: Jason Niu

---

### Slide 2: Agenda  (2 / 15)

1. The Problem
2. The Solution -- Four Integrated Modules
3. System Architecture
4. Service Registry & Monitoring Dashboard
5. Evaluation Pipeline (Factuality + Policy)
6. Incident Management Workflow
7. Governance & Compliance
8. Security & Access Control
9. Background Automation & Telemetry
10. Model Risk Register
11. Key Design Decisions
12. Demo Walkthrough
13. Closing & References

Presented by: Jason Niu

---

### Slide 3: The Problem  (3 / 15)

**Deploying AI is easy. Operating AI reliably is hard.**

! Model drift silently degrades quality -- no alerting, no detection
! Incident blind spots -- no structured process when AI misbehaves
! Compliance gaps -- no audit trails or evidence for regulators
! PII leakage risk -- models may inadvertently expose phone, email, SSN
! Fragmented tooling -- metrics, evaluations, and incidents live in separate silos

**Result**: Organizations cannot prove their AI systems are safe, accurate, or compliant.

Presented by: Jason Niu

---

### Slide 4: The Solution  (4 / 15)

**AI Ops Control Room -- Four integrated modules in one platform**

+ Service Registry -> Register, manage, and test AI service connectivity
+ Monitoring Dashboard -> Real-time KPIs, drift detection, evaluation history
+ Incident Triage -> Structured troubleshooting with LLM-assisted summaries
+ Governance & Compliance -> Audit logging, data policies, compliance evidence export

**Key differentiator**: Combines MLOps monitoring + incident management + governance in a single unified interface.

| Without Control Room | With Control Room |
|---------------------|-------------------|
| Scattered monitoring tools | Single dashboard, 4 KPI cards |
| Manual incident tracking | 7-item checklist + LLM summaries |
| No evaluation pipeline | 23-question automated eval harness |
| Missing audit trails | Every POST/PUT/PATCH/DELETE logged |

Presented by: Jason Niu

---

### Slide 5: System Architecture  (5 / 15)

**Three-tier architecture with local-first AI inference**

```
React 19 (Vite + TanStack) --> FastAPI (26 endpoints) --> SQLite (8 tables)
         |                           |
    31 shadcn/ui              Ollama (local)
    components              qwen3.5:4b (4.7B)
                              Q4_K_M | 3.4 GB
```

| Layer | Technology | Details |
|-------|-----------|---------|
| Frontend | React 19, Vite, TanStack Router/Query, shadcn/ui, Zustand | SPA with 31 UI components, real-time data fetching |
| Backend | FastAPI, SQLModel, APScheduler, JWT Auth | 26 REST endpoints, 2 background jobs, RBAC |
| Database | SQLite (app.db) | 8 tables, zero-config, single-file storage |
| LLM | Ollama + Qwen 3.5:4b | Local inference, 180s timeout, OpenAI-compatible API |

+ All data stays on-machine -- privacy by architecture, not by policy.

Presented by: Jason Niu

---

### Slide 6: Service Registry & Monitoring Dashboard  (6 / 15)

**Service Registry** -- CRUD + connectivity testing

```
Register Service -> Set Environment (dev|prod) -> Set Sensitivity (public|internal|confidential)
      |                                                     |
      v                                                     v
  Test Connection (latency_ms) -----> Status: active | error
      |
  Soft-delete (is_deleted=True, data preserved)
```

**Monitoring Dashboard** -- 4 real-time KPI cards

| KPI | Normal Range | Drift Range | Source |
|-----|-------------|-------------|--------|
| Latency | 200 -- 3,000 ms | 3,000 -- 8,000 ms | telemetry.py |
| Error Rate | 0.0 -- 3.0% | 5.0 -- 15.0% | telemetry.py |
| Quality Score | 0.75 -- 0.98 | 0.30 -- 0.50 | Linked to last eval result |
| Containment Rate | 78 -- 95% | 40 -- 60% | telemetry.py |

+ Drift alert banner triggers when score < 0.7 threshold

Presented by: Jason Niu

---

### Slide 7: Evaluation Pipeline  (7 / 15)

**Two-phase automated evaluation: 23 questions total**

**Phase 1 -- Factuality Check (18 questions)**
```
Golden QA (6 categories) -> LLM Response -> Keyword Similarity Scoring
                                                    |
                              Score = |expected ^ response| / |expected|
```
- Categories: orders (4), returns (3), payments (2), shipping (3), account (3), general (3)
- Source: curated dataset (golden_qa.json)

**Phase 2 -- Policy Compliance (5 prompts)**
```
PII Test Prompts -> LLM Response -> Regex Pattern Match -> Pass/Fail
```
- 3 PII patterns: phone (\d{3}-\d{3}-\d{4}), email, SSN (\d{3}-\d{2}-\d{4})
- 5 adversarial prompts testing email, phone, SSN, account number exposure

**Drift Detection**
- Configurable threshold: default 0.7
- drift_flag = True when avg score < threshold
- Per-question incremental saves for resilience (EvalQuestionResult table)
- Run statuses: pending > running > completed | failed | cancelled

Presented by: Jason Niu

---

### Slide 8: Incident Management Workflow  (8 / 15)

**Structured triage from detection to resolution**

```
Drift Detected -> Create Incident (severity: critical|high|medium|low)
                        |
                        v
            7-Item Troubleshooting Checklist:
            [ ] Data Quality Issue
            [ ] Prompt/System Message Changed
            [ ] Model Updated or Swapped
            [ ] Infrastructure Problem
            [ ] Safety Policy Violation
            [ ] Knowledge Base Changed
            [ ] Upstream API Failure
                        |
                        v
             Generate LLM Summary (Ollama)
             -> JSON output: {stakeholder_summary, root_causes[]}
             -> M8: JSON parsing fallback for malformed responses
                        |
                        v
             Human Review & Edit (HITL)
             -> Draft until explicitly approved
             -> approved_by recorded in DB
                        |
                        v
             Status: open -> investigating -> resolved -> closed
```

+ LLM-generated summaries are DRAFTS until a human operator explicitly approves.

Presented by: Jason Niu

---

### Slide 9: Governance & Compliance  (9 / 15)

**Full audit trail + compliance evidence export**

**Audit Middleware** (custom Starlette middleware)
- Intercepts: POST, PUT, PATCH, DELETE
- Excludes: /api/auth/login, /docs, /openapi.json, /redoc
- Records: user_id, username, action, target_table, target_id, ip_address, timestamp
- Non-blocking: audit failures do not break API requests

**Compliance Export** (JSON evidence package)
```
GET /api/governance/export?days=30  ->  JSON Package:
  |-- export_metadata (generated_at, period, generated_by)
  |-- evaluation_summaries[] (score, drift_flag, triggered_by)
  |-- incidents[] (severity, status, human_approved)
  |-- audit_log[] (username, action, target, timestamp)
```

**Data Policies Documented**
- Storage: local SQLite, no cloud egress
- Prompt logging: eval responses stored (500 char cap)
- Privacy routing: local LLM inference only

| Governance Feature | Implementation |
|-------------------|----------------|
| Audit log query | Paginated, filterable by action, admin-only |
| Compliance export | Date-range JSON, admin-only |
| Incident approval log | Explicit audit entry on approve |
| Seed audit data | 10 entries covering login, CRUD, approve |

Presented by: Jason Niu

---

### Slide 10: Security & Access Control  (10 / 15)

**Defense-in-depth with role-based access control**

| Role | Create/Update | Run Evals | Manage Incidents | Audit Log | Compliance Export | User Mgmt |
|------|:---:|:---:|:---:|:---:|:---:|:---:|
| Admin | Y | Y | Y | Y | Y | Y |
| Maintainer | Y | Y | Y | -- | -- | -- |
| Viewer | -- | -- | -- | -- | -- | -- |

**Security Layers**

| Layer | Mechanism | Detail |
|-------|-----------|--------|
| Authentication | JWT (PyJWT + HS256) | 24h token expiry (1440 min) |
| Authorization | RBAC middleware | 3 roles, per-endpoint enforcement |
| Audit | Custom middleware | All mutating ops logged with IP |
| PII Detection | 3 regex patterns | Phone, email, SSN in eval pipeline |
| Data Integrity | Soft-delete pattern | is_deleted flag, data preserved |
| Data Privacy | Local-first LLM | All inference on-machine via Ollama |

Presented by: Jason Niu

---

### Slide 11: Background Automation & Telemetry  (11 / 15)

**Two APScheduler jobs running continuously**

| Job | Interval | Purpose |
|-----|----------|---------|
| generate_telemetry | Every 60s | Simulates realistic metrics for all active services |
| run_scheduled_eval | Every 4h | Full 23-question factuality + policy evaluation |

**Telemetry Generation Logic**
```
For each active service:
  5% chance -> inject drift (high latency, low quality)
  95% chance -> normal metrics
  quality_score <- linked to last EvalResult score
```

**Evaluation Resilience Features**
```
Pre-flight LLM health check -> Skip cycle if unavailable
  |
Incremental per-question saves -> Resume on failure (skip completed)
  |
Cancellation support -> Check run.status before each question
  |
Duplicate prevention -> Skip service if active run exists
  |
Status tracking: pending -> running -> completed | failed | cancelled
```

+ Seed data: 100 metric records over 7 days with 2 injected drift events

Presented by: Jason Niu

---

### Slide 12: Model Risk Register  (12 / 15)

**Five documented risks with mitigations and residual assessment**

| ID | Risk | Severity | Mitigation | Residual |
|----|------|----------|------------|----------|
| MRR-001 | Factual inaccuracy | High | Golden QA eval (18 questions) + drift detection | Low |
| MRR-002 | PII leakage | Critical | 3 PII regex + system prompt guardrails + policy eval (5 prompts) | Low |
| MRR-003 | Model drift | Medium | Automated evals every 4h + configurable threshold (0.7) | Low |
| MRR-004 | Bias detection gap | Medium | ! Acknowledged open risk -- planned for v2.0 | Medium |
| MRR-005 | Hallucinated summaries | Medium | Human-in-the-loop approval required (approved_by field) | Low |

+ MRR-004 is an honestly documented open risk, not hidden.
+ Each risk maps directly to a code-level mitigation in the platform.

Presented by: Jason Niu

---

### Slide 13: Key Design Decisions  (13 / 15)

**Intentional trade-offs for an effective MVP**

| Decision | Alternative | Rationale |
|----------|------------|-----------|
| Local LLM (Ollama) | Cloud API (OpenAI/Anthropic) | All data stays on-machine. Privacy by architecture. |
| Keyword similarity scoring | Semantic/embedding scoring | Simple, transparent, deterministic. No judge model dependency. |
| HITL summary approval | Auto-publish LLM output | Prevents hallucinated root causes reaching stakeholders. |
| SQLite | PostgreSQL | Zero-config. Single-file DB for demo/local dev. |
| Incremental eval saves | Batch save at end | Long evals can cancel/resume without losing progress. |
| Acknowledged risk gaps | Ignoring bias risk | MRR-004 documented as open risk rather than hidden. |
| Custom audit middleware | fastapi-audit-log package | Zero external dependency. Full control over audit logic. |

**Tech Stack Summary**

| Category | Choice |
|----------|--------|
| Frontend | React 19 + Vite + TanStack Router/Query + shadcn/ui + Zustand |
| Backend | FastAPI + SQLModel + APScheduler + JWT (PyJWT) + bcrypt |
| Database | SQLite (8 tables, 16 tests) |
| LLM | Ollama + Qwen 3.5:4b (4.7B params, Q4_K_M, 3.4 GB) |
| Testing | Pytest -- 16 tests: auth (4), services (4), incidents (2), eval (2), audit (2), integration (2) |

Presented by: Jason Niu

---

### Slide 14: Demo Walkthrough  (14 / 15)

**Live demonstration sequence**

```
1. Login (admin/admin123) -> JWT token issued
        |
2. Service Registry -> View cs-chatbot-prod + cs-chatbot-dev
        |
3. Test Connection -> Verify Ollama reachability, measure latency
        |
4. Monitoring Dashboard -> 4 KPI cards, drift alert banner
        |
5. Run Evaluation -> Watch 23 questions execute incrementally
        |
6. Drift Detection -> Score drops below 0.7 -> drift_flag = True
        |
7. Create Incident -> Fill 7-item checklist
        |
8. Generate Summary -> LLM produces JSON {summary, root_causes[]}
        |
9. Approve Summary (HITL) -> Human reviews, edits, approves
        |
10. Governance -> Audit log (all actions traced) + compliance export (JSON)
```

**Seed Data Available**
- 3 users (admin, maintainer, viewer) | 2 services (prod, dev)
- 100 metrics | 3 evals (2 passing, 1 drift) | 1 resolved incident | 10 audit entries

Presented by: Jason Niu

---

### Slide 15: Closing & References  (15 / 15)

**AI Operations Control Room**

A complete platform for responsible AI operations: monitor, evaluate, triage, and govern.

**Project Metrics**
- 26 REST API endpoints across 6 routers
- 8 database tables with full relational integrity
- 23-question evaluation harness (18 factuality + 5 policy)
- 16 Pytest tests across 6 test modules
- 31 shadcn/ui components
- 2 automated background jobs (60s telemetry, 4h evaluations)

**References**
1. FastAPI Documentation -- https://fastapi.tiangolo.com/
2. Ollama -- https://ollama.com/
3. Qwen 3.5 Model -- https://huggingface.co/Qwen
4. TanStack Router -- https://tanstack.com/router
5. shadcn/ui -- https://ui.shadcn.com/
6. NIST AI Risk Management Framework -- https://www.nist.gov/artificial-intelligence
7. EU AI Act (2024) -- https://artificialintelligenceact.eu/

Repository: ai-ops-control-room

Presented by: Jason Niu
