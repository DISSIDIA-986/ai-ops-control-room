# Maintenance Runbook

Operational procedures for the AI Ops Control Room.

## Quick Start

```bash
# Start backend
cd backend && uvicorn app.main:app --reload --port 8000

# Start frontend
cd frontend && pnpm dev

# Or use Makefile
make dev          # Start both servers
make seed         # Re-seed database
make test         # Run all tests
make clean        # Remove app.db + frontend dist
```

## Default Credentials

| Username | Password | Role |
|----------|----------|------|
| admin | admin123 | admin |
| maintainer1 | maint123 | maintainer |
| viewer1 | view123 | viewer |

## Routine Operations

### 1. Monitor Dashboard Health

- Check the Monitoring Dashboard for drift alerts (red banner)
- Review latency and error rate metrics
- Normal latency: 200-3000ms
- Incident-level latency: >3000ms

### 2. Run Manual Evaluation

1. Navigate to Dashboard
2. Select a service from the dropdown
3. Click "Run Evaluation"
4. Check if drift flag appears
5. If drift detected, create an incident

### 3. Triage an Incident

1. Navigate to Incidents → Create Incident
2. Select affected service and severity
3. Describe symptoms
4. Work through 7-item troubleshooting checklist:
   - Data Quality Issue
   - Prompt/System Message Changed
   - Model Updated or Swapped
   - Infrastructure Problem
   - Safety Policy Violation
   - Knowledge Base Changed
   - Upstream API Failure
5. Generate LLM Summary (creates a draft)
6. Review and edit the draft
7. Approve the summary (human-in-the-loop)
8. Update status: Open → Investigating → Resolved → Closed

### 4. Export Compliance Evidence

1. Navigate to Governance → Compliance Export tab (admin only)
2. Set the period (days)
3. Click Export JSON
4. File contains: evaluations, incidents, audit log entries

## Troubleshooting

### Backend won't start

```bash
# Check if Ollama is running
curl http://localhost:11434/v1/models

# Check if model is available
ollama list | grep qwen3.5:4b

# Pull model if missing
ollama pull qwen3.5:4b
```

### Frontend shows blank page

```bash
# Check if backend is running
curl http://localhost:8000/api/auth/me

# Rebuild frontend
cd frontend && pnpm build
```

### Evaluation returns low scores

1. Verify Ollama is responding: test connection from Service Registry
2. Check `data/golden_qa.json` exists and is valid JSON
3. Review model response quality manually
4. Check if model was recently updated (`ollama list`)

### Database reset

```bash
rm backend/app.db
cd backend && python -m seed_data
# Or: make clean && make seed
```

## Background Jobs

| Job | Interval | Purpose |
|-----|----------|---------|
| generate_telemetry | 60 seconds | Generates simulated metrics for all active services |
| run_scheduled_eval | 4 hours | Runs factuality + policy evaluation automatically |

Jobs start automatically with the backend server via APScheduler.

## Architecture Notes

- **Database**: SQLite (`app.db`) — no external DB server needed
- **LLM**: Ollama running locally — all data stays on-machine
- **Auth**: JWT tokens, 24-hour expiry, stored in browser cookies
- **Audit**: Custom middleware logs all mutating requests
- **Soft Delete**: Services are marked `is_deleted=True`, not removed from DB
