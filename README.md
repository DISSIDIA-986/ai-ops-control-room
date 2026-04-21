# AI Operations Control Room

A 4-module web application for monitoring, evaluating, triaging, and governing an AI customer service chatbot. Built for ARTI-409-A (AI Management & Maintenance).

## Architecture

```
React 19 (Vite + TanStack Router)  →  FastAPI  →  SQLite
                                         ↓
                                    Ollama (qwen3.5:4b)
```

- **Frontend**: React 19, Vite, TanStack Router/Query, shadcn/ui, Zustand
- **Backend**: FastAPI, SQLModel, JWT auth, APScheduler
- **LLM**: Ollama local mode (qwen3.5:4b) via OpenAI-compatible API
- **Database**: SQLite (single file, no external server)

## Modules

1. **Overview** (`/`) — Landing page with hero, architecture diagrams (product, system, evaluation pipeline), and a clickable 5-node business flow that walks visitors through the full loop: Register → Run Eval → Drift → Incident → Approve & Export. One-click "Run Quick Eval" CTA jumps to Monitoring with auto-trigger (`/monitoring?quick=1`).
2. **Service Registry** (`/registry`) — Register and manage AI services, test LLM connections
3. **Monitoring Dashboard** (`/monitoring`) — Real-time metrics, drift detection, Quick Eval (7Q demo) and Full Eval (36Q) modes with real-time progress tracking, LLM-as-judge semantic scoring (optional). Auto-selects the prod service; `?demo=1` pulses the Quick Eval button.
4. **Incident Triage & Maintenance Planner** (`/incidents`) — Create incidents with timeline, 7-item troubleshooting checklist, LLM-generated summaries with human-in-the-loop approval, maintenance plan editor (risk level, rollback plan, validation steps, scheduled date, human approval), schedule evaluation runs from maintenance plan
5. **Governance & Compliance** (`/governance`) — Audit log, data policy documentation, compliance evidence export (includes maintenance actions)

## Prerequisites

- Python 3.11+
- Node.js 20+ and pnpm
- [Ollama](https://ollama.ai) with `qwen3.5:4b` model

```bash
ollama pull qwen3.5:4b
```

## Quick Start

```bash
# 1. Clone and enter directory
cd final_project/ai-ops-control-room

# 2. Backend setup
cp .env.example .env
cd backend
pip install -r requirements.txt
python -m seed_data          # Seed with demo data
uvicorn app.main:app --reload --port 8741 &

# 3. Frontend setup
cd ../frontend
pnpm install
pnpm dev &

# 4. Open http://localhost:5790
# Login: admin / admin123
```

Or use the Makefile:

```bash
make dev    # Start both servers
make seed   # Re-seed database
make test   # Run backend tests
make clean  # Reset database + frontend build
```

## Default Users

| Username | Password | Role |
|----------|----------|------|
| admin | admin123 | admin (full access) |
| maintainer1 | maint123 | maintainer (read/write) |
| viewer1 | view123 | viewer (read-only) |

## API Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | /api/auth/login | None | JWT login |
| GET | /api/auth/me | Any | Current user |
| GET | /api/services | Any | List services |
| POST | /api/services | Admin/Maint | Create service |
| DELETE | /api/services/{id} | Admin | Soft-delete service |
| POST | /api/services/{id}/test | Admin/Maint | Test LLM connection |
| GET | /api/services/{id}/metrics | Any | Get metrics |
| GET | /api/services/{id}/evaluations | Any | List evaluations |
| POST | /api/services/{id}/evaluations/run?mode=full\|quick | Admin/Maint | Run evaluation (full: 36Q, quick: 7Q) |
| GET | /api/services/{id}/evaluations/history | Any | Score history for charting |
| GET | /api/services/{id}/evaluations/runs/compare | Any | Side-by-side run comparison |
| GET | /api/services/{id}/evaluations/runs/{id}/questions | Any | Per-question results |
| GET | /api/services/{id}/drift | Any | Drift status |
| GET | /api/incidents | Any | List incidents |
| POST | /api/incidents | Admin/Maint | Create incident |
| PUT | /api/incidents/{id} | Admin/Maint | Update incident |
| POST | /api/incidents/{id}/generate-summary | Admin/Maint | Generate LLM summary |
| POST | /api/incidents/{id}/approve-summary | Admin/Maint | Approve summary |
| GET | /api/governance/audit-log | Admin | Audit log |
| GET | /api/governance/export | Admin | Compliance export |

## Testing

```bash
cd backend
pytest -v
```

58 tests covering: auth, CRUD, RBAC, incident lifecycle (including timeline field), evaluation + drift detection, audit logging, Quick Eval mode, multi-dimensional scoring (reference_coverage, factual_accuracy, harmful_content), PII regex with false-positive exclusion, policy dimensions (injection, hallucination, off-topic, tone), compliance export with maintenance actions.

## Demo Data

Seed realistic evaluation history for demo/presentation:

```bash
python -m scripts.seed_demo_data
```

Creates 6 historical evaluation runs showing score improvement over time (factuality: 0.35 → 0.51, policy: 0.85 → 1.00).

## Architecture Diagrams

Three SVGs power the Overview page and live in `frontend/public/diagrams/` (served at `/diagrams/*.svg`). Sources are in `docs/diagrams/`:

- `product-architecture.svg` — business view (user → service → data flow)
- `system-architecture.svg` — technical view (components, frameworks, deployment)
- `eval-flow.svg` — evaluation pipeline flowchart (generated via fireworks-tech-graph, no runtime mermaid dependency)

Docs-only (not served by frontend):

- [`docs/diagrams/erd.svg`](docs/diagrams/erd.svg) — SQLite schema ERD (8 tables, crow's foot notation)
- [`docs/diagrams/eval_flow.md`](docs/diagrams/eval_flow.md) — end-to-end evaluation sequence diagram

## Documentation

- `DESIGN.md` — Design system (Satoshi/DM Sans/Geist fonts, sky-600 palette, spacing)
- `docs/PromptChangeLog.md` — LLM prompt version history
- `docs/ModelRiskRegister.md` — Risk assessment (MRR-001 through MRR-005)
- `docs/EvalDatasetCard.md` — Golden Q&A dataset documentation
- `docs/judge-audit-report.md` — DeepSeek V3 judge adversarial audit report
- `docs/MaintenanceRunbook.md` — Operational procedures
- `docs/MVP_Overview.md` — MVP architecture and evaluation pipeline writeup
- `docs/presentation_content.md` — Class presentation deck (12 slides)
