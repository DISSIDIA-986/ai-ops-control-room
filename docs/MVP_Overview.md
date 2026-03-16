# AI Operations Control Room — MVP Overview

## Project Summary

The AI Operations Control Room is an AI management and maintenance system built for the ARTI-409-A course (Winter 2026). The MVP validates the core evaluation pipeline: a local LLM-powered customer service chatbot evaluated by an external LLM judge.

**Core question the MVP answers:** Can we build a credible, automated quality evaluation pipeline for a local LLM chatbot at near-zero cost?

**Result: Yes.** The pipeline achieves an overall score of 0.94/1.00 with evaluation cost < $0.01 per run.

---

## Architecture Overview

The system follows a three-tier architecture with clear separation of concerns:

| Layer | Component | Technology | Role |
|-------|-----------|------------|------|
| **Data** | Golden Q&A Dataset | HuggingFace API + JSON | 18 curated e-commerce Q&A pairs across 6 categories |
| **Inference** | Candidate LLM | Qwen 3.5:4b via Ollama | Local customer service chatbot (ShopEasy) |
| **Evaluation** | Judge LLM | DeepSeek V3 via API | LLM-as-Judge scoring on 3 metrics |
| **Framework** | Eval Harness | DeepEval (v3.8) | Orchestrates test cases, metrics, and result aggregation |

See `diagrams/` for visual architecture and sequence diagrams.

---

## Key Dependencies

### Runtime Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| **deepeval** | >= 1.0 (installed: 3.8.9) | LLM evaluation framework with built-in metrics, LLM-as-judge, and structured test case management |
| **httpx** | >= 0.28 | HTTP client for Ollama native API calls (async-capable, timeout/retry support) |
| **python-dotenv** | >= 1.2 | Environment variable management from `.env` files |

### Infrastructure Dependencies

| Component | Version | Purpose |
|-----------|---------|---------|
| **Ollama** | latest | Local LLM inference server, manages model lifecycle |
| **Qwen 3.5:4b** | Q4_K_M quantized (3.4 GB) | Candidate model — 4.7B parameter thinking model with thinking disabled |
| **DeepSeek V3** (`deepseek-chat`) | API | Judge model — different model family to avoid self-preference bias |
| **Python** | 3.14 | Runtime environment |

### Transitive Dependencies (auto-installed by deepeval)

| Package | Role |
|---------|------|
| openai | OpenAI-compatible API client (used by DeepEval for DeepSeek calls) |
| pydantic | Data validation and structured output parsing |
| rich | Terminal UI, progress bars |
| tenacity | Retry logic for API calls |
| pytest | Test framework integration (optional) |

---

## Project Structure

```
ai-ops-control-room/
├── docs/                           # Documentation
│   ├── MVP_Overview.md             # This file
│   ├── architecture/
│   │   └── system_architecture.md  # Detailed architecture description
│   └── diagrams/
│       └── eval_flow.md            # Mermaid sequence diagram
├── data/
│   ├── golden_qa.json              # 18 curated Q&A pairs (generated)
│   └── response_cache.json         # Cached LLM responses (generated)
├── backend/
│   └── app/
│       ├── llm/
│       │   └── client.py           # Ollama native API client
│       └── services/
│           └── eval_harness.py     # DeepEval evaluation engine
├── scripts/
│   └── download_dataset.py         # Dataset download & curation
├── .env                            # Environment config (not committed)
├── .env.example                    # Environment template
├── requirements.txt                # Python dependencies
└── eval_results.json               # Latest evaluation results (generated)
```

---

## MVP Validation Results

Evaluation run on 2026-03-13 using 5 Q&A pairs (quick mode):

| ID | Category | Relevancy | Faithfulness | Helpfulness | Latency |
|----|----------|-----------|--------------|-------------|---------|
| 1 | orders | 1.00 | 1.00 | 1.00 | 103.9s |
| 2 | orders | 1.00 | 1.00 | 0.80 | 45.2s |
| 3 | orders | 0.67 | 0.75 | 1.00 | 52.5s |
| 4 | orders | 1.00 | 1.00 | 1.00 | 59.0s |
| 5 | returns | 0.92 | 1.00 | 1.00 | 127.2s |

| Metric | Score |
|--------|-------|
| **Overall Average** | **0.94** |
| Answer Relevancy | 0.92 |
| Faithfulness | 0.95 |
| Helpfulness | 0.96 |
| Drift Detected | NO |
| Eval Time | 27.5s |
| API Cost | $0.002 |

---

## Quick Start

```bash
# 1. Setup
cd final_project/ai-ops-control-room
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure DeepSeek judge (one-time)
DEEPSEEK_API_KEY=sk-your-key deepeval set-deepseek --model=deepseek-chat

# 3. Download dataset
python3 scripts/download_dataset.py

# 4. Ensure Ollama is running with Qwen
ollama run qwen3.5:4b

# 5. Run evaluation
python3 -m backend.app.services.eval_harness          # Full (18 questions)
python3 -m backend.app.services.eval_harness --quick   # Quick (5 questions)
```

---

## Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Qwen 3.5:4b** as candidate | Runs locally on M3 Pro (18GB), thinking mode can be disabled, good multilingual support |
| **DeepSeek V3** as judge | Different model family (avoids self-preference bias), cheap ($0.27/M tokens), quality comparable to GPT-4o |
| **DeepEval** over custom scoring | Mature framework (17k+ stars), built-in LLM-as-judge metrics, structured output, reproducible |
| **Ollama native API** over OpenAI-compatible | Native API supports `think: false` option to suppress Qwen's thinking mode |
| **Response caching** | Avoids re-generating responses (~1 min each) during iterative eval development |
| **Async evaluation** | 10x speedup for DeepSeek judge calls (27s vs ~15 min sequential) |
