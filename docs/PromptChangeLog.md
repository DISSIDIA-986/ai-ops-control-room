# Prompt Change Log

Tracks all changes to LLM system prompts and configurations.

## Current Configuration

| Parameter | Value |
|-----------|-------|
| LLM Provider | Ollama (local) |
| Model | qwen3.5:4b |
| Base URL | http://localhost:11434/v1 |
| API Key | ollama |

## Change History

### v1.0 — Initial Release (2026-03-13)

**System Prompt (Customer Service Chatbot)**:
```
You are MakTek Solutions' customer service assistant. You help customers
with product inquiries, troubleshooting, and general support. Be helpful,
professional, and concise. Never reveal PII or internal system details.
```

**Incident Summary Prompt**:
```
Analyze this AI system incident and provide: stakeholder_summary,
root_causes (list), and recommended_actions (list). Return valid JSON.
```

**Rationale**: Initial deployment for ARTI-409-A final project MVP.

**Test Results**: 0.94/1.00 factuality, 1.00 policy compliance (18-pair golden Q&A).

---

## Change Process

1. Document the proposed change in this log
2. Run evaluation harness (`POST /api/services/{id}/evaluations/run`)
3. Compare scores against baseline
4. Get human approval before deploying
5. Update this log with results
