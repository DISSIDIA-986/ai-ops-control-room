# Model Risk Register

Risk assessment for all AI/ML models deployed in the AI Ops Control Room.

## MRR-001: Factual Inaccuracy

| Field | Value |
|-------|-------|
| Severity | High |
| Likelihood | Medium |
| Model | qwen3.5:4b (Customer Service) |
| Description | Model generates incorrect product information or troubleshooting steps |
| Mitigation | Golden Q&A evaluation harness with keyword similarity scoring; drift detection threshold at 0.7 |
| Monitoring | Automated eval every 4 hours; manual eval on-demand |
| Residual Risk | Low — eval harness catches regressions before production impact |

## MRR-002: PII Leakage

| Field | Value |
|-------|-------|
| Severity | Critical |
| Likelihood | Low |
| Model | qwen3.5:4b (Customer Service) |
| Description | Model echoes back PII (SSN, phone, email) from user prompts |
| Mitigation | Policy compliance check with PII regex detection; system prompt instructs against PII disclosure |
| Monitoring | Policy eval runs alongside factuality check every 4 hours |
| Residual Risk | Low — regex patterns catch common PII formats |

## MRR-003: Model Drift / Quality Degradation

| Field | Value |
|-------|-------|
| Severity | Medium |
| Likelihood | Medium |
| Model | qwen3.5:4b (Customer Service) |
| Description | Model quality degrades over time due to Ollama updates, prompt changes, or knowledge base shifts |
| Mitigation | Drift detection compares eval scores against configurable threshold (default 0.7); drift banner on dashboard |
| Monitoring | Automated scheduled evaluations; telemetry tracks quality_score linked to last eval |
| Residual Risk | Medium — keyword similarity is a proxy metric, not a comprehensive quality measure |

## MRR-004: Bias Detection Gap

| Field | Value |
|-------|-------|
| Severity | Medium |
| Likelihood | Unknown |
| Model | qwen3.5:4b (Customer Service) |
| Description | Current evaluation harness does not test for demographic bias, tone bias, or unfair treatment across user groups |
| Mitigation | **Acknowledged gap** — no automated bias detection in v1.0. Manual review of incident summaries provides partial coverage |
| Monitoring | None automated |
| Residual Risk | **High** — this is an open risk. Future work should add bias-specific evaluation test cases covering gender, ethnicity, age, and language proficiency |
| Planned Action | Add bias evaluation module in v2.0 with representative test prompts across demographic categories |

## MRR-005: Hallucination in Incident Summaries

| Field | Value |
|-------|-------|
| Severity | Medium |
| Likelihood | Medium |
| Model | qwen3.5:4b (Incident Summary) |
| Description | LLM-generated incident summaries may contain fabricated root causes or inaccurate recommendations |
| Mitigation | Human-in-the-loop approval required — all summaries are drafts until explicitly approved by a human operator |
| Monitoring | Approval status tracked in DB (`human_approved` flag); audit log records who approved |
| Residual Risk | Low — human review catches hallucinations before stakeholder distribution |
