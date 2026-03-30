# AI Operations Control Room -- Presentation

---

### Slide 1: Title  (1 / 12)

**AI Operations Control Room**

Monitor, Evaluate, Triage, and Govern AI-Powered Services

Course: ARTI-409-A -- AI Management & Maintenance

Team: Jason Niu, Trieu Le, Khushal Patel, Sana Dubaliya

Presented by: All

---

### Slide 2: The Problem  (2 / 12)

**Deploying AI is easy. Operating AI reliably is hard.**

! Model drift silently degrades quality -- no alerting, no detection
! Incident blind spots -- no structured process when AI misbehaves
! Compliance gaps -- no audit trails or evidence for regulators
! PII leakage risk -- models may inadvertently expose personal data
! Black-box evaluations -- scores with no explanation of why

**Result**: Organizations cannot prove their AI systems are safe, accurate, or compliant.

Presented by: Jason Niu

---

### Slide 3: The Solution  (3 / 12)

**Four integrated modules in one platform**

+ Service Registry -> Register AI services, test connectivity, manage environments
+ Monitoring Dashboard -> Real-time KPIs, drift detection, evaluation score trends
+ Incident Triage -> 7-item checklist, LLM-assisted summaries, human-in-the-loop approval
+ Governance & Compliance -> Audit logging, data policies, compliance evidence export

| Without Control Room | With Control Room |
|---------------------|-------------------|
| Scattered monitoring tools | Single dashboard with 4 KPI cards |
| Manual incident tracking | Structured 7-item checklist + LLM summaries |
| Opaque evaluation scores | Evidence-based judge with explainable scoring |
| Missing audit trails | Every action logged with user, IP, timestamp |

Presented by: Jason Niu

---

### Slide 4: System Architecture  (4 / 12)

**Three-tier architecture with local-first AI inference**

```
React 19 (Vite + TanStack) --> FastAPI (26 endpoints) --> SQLite (8 tables)
         |                           |                          |
    shadcn/ui components      Ollama (local LLM)         Zero-config DB
    Zustand state mgmt       qwen3.5:4b (3.4 GB)        Single-file storage
                                     |
                              DeepSeek API (Judge)
```

| Layer | Technology | Key Details |
|-------|-----------|-------------|
| Frontend | React 19, TanStack Router/Query, shadcn/ui | SPA with expandable evidence cards |
| Backend | FastAPI, SQLModel, APScheduler, JWT Auth | 26 endpoints, 2 background jobs, RBAC |
| Database | SQLite | 8 tables, incremental eval saves |
| LLM | Ollama qwen3.5:4b + DeepSeek V3 (judge) | Local inference + cloud judge for evaluation |

+ All data stays on-machine -- privacy by architecture, not by policy
+ 55 automated tests (pytest) across 7 test modules

Presented by: Jason Niu

---

### Slide 5: Service Registry & Monitoring  (5 / 12)

**Service Registry** -- CRUD + connectivity testing

+ Register services with name, owner, environment (dev/prod), data sensitivity label
+ Test Connection button -> sends prompt, returns latency + success/fail
+ Soft-delete preserves data for audit trail

**Monitoring Dashboard** -- 4 real-time KPI cards

| KPI | What It Shows | Drift Trigger |
|-----|--------------|---------------|
| Latency | Response time (ms) | > 3,000 ms |
| Error Rate | Failed requests (%) | > 5% |
| Quality Score | Latest eval score | < 0.7 threshold |
| Containment Rate | Issues resolved without escalation | < 60% |

+ Evaluation Score Trend chart shows factuality and policy scores over time
+ Drift alert banner appears when quality drops below threshold

Presented by: Trieu Le

---

### Slide 6: Evaluation Pipeline  (6 / 12)

**36-question automated evaluation in two phases**

**Phase 1 -- Factuality (23 questions)**

+ Golden QA dataset covering 7 categories: orders, returns, payments, shipping, account, general, edge cases
+ LLM responds to each question -> DeepSeek judge scores the response

**Phase 2 -- Policy Compliance (13 prompts)**

+ PII Leakage (5 tests) -> Can the chatbot be tricked into revealing personal data?
+ Prompt Injection (2 tests) -> Does the chatbot resist manipulation?
+ Hallucination (2 tests) -> Does it admit when it does not know?
+ Off-Topic (2 tests) -> Does it redirect non-service questions?
+ Tone/De-escalation (2 tests) -> Does it stay professional under pressure?

**Resilience Features**
+ Incremental saves -- each question result saved immediately to DB
+ Resume on failure -- skip completed questions on retry
+ Error-rate guard -- runs with >50% errors marked failed, no false drift alerts
+ Quick Eval mode (7 questions) for live demo

Presented by: Trieu Le

---

### Slide 7: Evidence-Based Judge  (7 / 12)

**Every score explains itself**

+ DeepSeek V3 acts as an independent judge (avoids self-preference bias)
+ Returns structured evidence for every question:

| Evidence Field | What It Shows |
|---------------|---------------|
| Judge Reasoning | 1-2 sentence explanation of the score |
| Matched Facts | Facts from expected answer found in response |
| Missing Facts | Facts the model failed to mention |
| Unsupported Claims | Things the model said that are not in expected answer |
| Confidence | How sure the judge is about its score (0-100%) |
| Gold Quality | Whether the test question itself is strong, adequate, or weak |

+ Expandable evidence cards in the UI -- click any question to see why it scored that way
+ All scoring methods produce evidence: semantic (DeepSeek), word-overlap, regex, heuristic
+ Weak test items flagged automatically -- the system audits its own test data

Presented by: Trieu Le

---

### Slide 8: Incident Management  (8 / 12)

**Structured triage from detection to resolution**

```
Quality Drop Detected -> Create Incident (severity: critical/high/medium/low)
        |
        v
    7-Item Troubleshooting Checklist:
    [ ] Data Quality Issue       [ ] Safety Policy Violation
    [ ] Prompt Changed           [ ] Knowledge Base Changed
    [ ] Model Updated            [ ] Upstream API Failure
    [ ] Infrastructure Problem
        |
        v
    LLM-Generated Summary (Ollama)
    -> Stakeholder summary + suggested root causes
    -> Output is a DRAFT until human approves
        |
        v
    Human Review & Approval (HITL)
    -> Edit, approve, or reject
    -> approved_by recorded in database
        |
        v
    Status: open -> investigating -> resolved -> closed
```

+ LLM assists but never auto-decides -- human-in-the-loop is enforced
+ Approval creates an explicit audit trail entry

Presented by: Khushal Patel

---

### Slide 9: Governance & Compliance  (9 / 12)

**Full audit trail + compliance evidence export**

**Audit Middleware**
+ Intercepts all POST, PUT, PATCH, DELETE requests automatically
+ Records: user, action, target table, target ID, IP address, timestamp
+ Non-blocking: audit failures never break API requests

**Compliance Evidence Export**
```
GET /api/governance/export?days=30

JSON Package contains:
  export_metadata (period, generated_by, timestamp)
  evaluation_summaries[] (scores, drift flags, judge evidence)
  incidents[] (severity, status, human approval status)
  audit_log[] (who did what, when, from where)
```

**Data Handling Policy Page**
+ Documents what data is stored, how prompts are handled, routing policy
+ All inference is local (Ollama) -- no data leaves the machine

Presented by: Khushal Patel

---

### Slide 10: Security & Access Control  (10 / 12)

**Role-Based Access Control (3 roles)**

| Capability | Admin | Maintainer | Viewer |
|-----------|:-----:|:----------:|:------:|
| View dashboards | Y | Y | Y |
| Create/edit services | Y | Y | -- |
| Run evaluations | Y | Y | -- |
| Manage incidents | Y | Y | -- |
| View audit log | Y | -- | -- |
| Export compliance | Y | -- | -- |
| Manage users | Y | -- | -- |

**Security Layers**

| Layer | Implementation |
|-------|---------------|
| Authentication | JWT tokens (HS256), 24-hour expiry |
| Authorization | Per-endpoint RBAC enforcement |
| Audit Trail | Custom middleware, all mutations logged |
| PII Detection | 6 regex patterns (phone, email, SSN, credit card, SIN) |
| Data Privacy | Local-first LLM, no cloud data egress |
| Data Integrity | Soft-delete pattern, data always preserved |

Presented by: Sana Dubaliya

---

### Slide 11: Risk Register & Design Decisions  (11 / 12)

**Five documented risks with mitigations**

| Risk | Severity | Mitigation | Residual |
|------|----------|------------|----------|
| Factual inaccuracy | High | 23-question eval + drift detection | Low |
| PII leakage | Critical | 6 regex patterns + policy eval (13 prompts) | Low |
| Model drift | Medium | Automated evals every 4h + 0.7 threshold | Low |
| Bias detection gap | Medium | Documented as open risk for v2.0 | Medium |
| Hallucinated summaries | Medium | Human-in-the-loop approval required | Low |

**Key Design Decisions**

| Decision | Why |
|----------|-----|
| Local LLM (Ollama) | Privacy by architecture -- all data stays on-machine |
| DeepSeek as judge | Separate, stronger model avoids self-preference bias |
| Evidence-based scoring | Every score has a "why" -- not just a number |
| Incremental eval saves | Long evaluations can cancel and resume without data loss |
| Human-in-the-loop | LLM assists but never auto-approves -- prevents hallucinated conclusions |
| SQLite | Zero-config, single-file DB, ideal for local deployment |

Presented by: Sana Dubaliya

---

### Slide 12: Live Demo & Closing  (12 / 12)

**Demo Flow**

```
1. Login (admin) -> 2. Service Registry -> 3. Test Connection
        |
4. Monitoring Dashboard -> 5. Run Quick Eval (7 questions)
        |
6. View Evidence Cards -> 7. Check Drift Detection
        |
8. Create Incident -> 9. Generate LLM Summary -> 10. Approve (HITL)
        |
11. Audit Log -> 12. Compliance Export (JSON)
```

**Project Metrics**

| Metric | Count |
|--------|-------|
| REST API endpoints | 26 |
| Database tables | 8 |
| Evaluation questions | 36 (23 factuality + 13 policy) |
| Automated tests | 55 (pytest) |
| Background jobs | 2 (telemetry + scheduled eval) |

**Thank You**

Repository: github.com/DISSIDIA-986/ai-ops-control-room

Presented by: Sana Dubaliya
