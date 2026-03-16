# System Architecture — AI Operations Control Room MVP

## Component Overview

The MVP consists of four logical components connected through well-defined interfaces:

### 1. Data Layer — Golden Q&A Dataset

**Source:** MakTek/Customer_support_faqs_dataset (HuggingFace)

- 200 raw Q&A pairs fetched via HF Datasets Server REST API (paginated, 100/page)
- Deduplicated and classified into 6 categories using keyword matching
- 18 unique pairs curated, sorted by answer length (preferring informative answers)

**Categories:**
- Orders & Tracking (4 pairs)
- Returns & Refunds (3 pairs)
- Payments (2 pairs)
- Shipping (3 pairs)
- Account Management (3 pairs)
- General/Product (3 pairs)

### 2. Inference Layer — Ollama + Qwen 3.5:4b

**API:** Ollama native REST API (`POST /api/chat`)

**Configuration:**
- Model: `qwen3.5:4b` (4.7B parameters, Q4_K_M quantization, 3.4 GB)
- Thinking mode: disabled (`options.think: false`)
- Streaming: disabled (`stream: false`)
- System prompt: ShopEasy customer service persona
- Timeout: 300s with 2 retries on timeout

**Interface:**
```
chat(question: str) -> {"content": str, "latency_ms": float}
test_connection()   -> {"ok": bool, "model": str, "latency_ms": float, "error": str|None}
```

### 3. Evaluation Layer — DeepEval + DeepSeek Judge

**Framework:** DeepEval v3.8.9

**Judge Model:** DeepSeek V3 (`deepseek-chat`) via OpenAI-compatible API

**Metrics:**

| Metric | DeepEval Class | What It Measures |
|--------|---------------|------------------|
| Answer Relevancy | `AnswerRelevancyMetric` | Does the response address the question? Extracts statements and checks each for relevance. |
| Faithfulness | `FaithfulnessMetric` | Is the response grounded in reference data? Uses `expected_answer` as `retrieval_context`. |
| Helpfulness | `GEval` (custom) | Custom rubric: practical, actionable, complete, empathetic. 4-step evaluation. |

**Key Design: Why `expected_answer` as `retrieval_context`?**

FaithfulnessMetric is designed for RAG pipelines — it checks if output is grounded in `retrieval_context`. Since this MVP has no RAG retrieval step, we repurpose the `expected_answer` as the ground truth context. This measures whether the model's response is consistent with the reference answer, which is a reasonable proxy for factual grounding.

### 4. Orchestration — Eval Harness

The eval harness coordinates the full pipeline:

1. **Health check** — verify Ollama is running and model is loaded
2. **Data load** — read golden_qa.json (with optional quick mode: 5 pairs)
3. **Response generation** — call Qwen for each question (with response caching)
4. **Test case construction** — build `LLMTestCase` objects with input/output/expected/context
5. **Evaluation** — DeepEval runs 3 metrics per test case via DeepSeek judge (async, 10 concurrent)
6. **Aggregation** — compute per-metric averages, check drift threshold (< 0.6)
7. **Output** — print summary table + save `eval_results.json`

## Data Flow

```
HuggingFace API ──→ download_dataset.py ──→ golden_qa.json
                                                  │
                                                  ▼
                                          eval_harness.py
                                           ┌──────┴──────┐
                                           │              │
                                     Ollama API    DeepSeek API
                                    (Qwen 3.5:4b)  (Judge LLM)
                                           │              │
                                           └──────┬──────┘
                                                  ▼
                                          eval_results.json
```

## Environment Configuration

All configuration is managed via environment variables (`.env` file):

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server address |
| `OLLAMA_MODEL` | `qwen3.5:4b` | Model identifier for chat API |
| `DEEPEVAL_JUDGE_MODEL` | `deepseek-chat` | Judge model name |
| `DEEPEVAL_JUDGE_BASE_URL` | `https://api.deepseek.com/v1` | Judge API endpoint |
| `DEEPEVAL_JUDGE_API_KEY` | — | DeepSeek API key (required) |

## Performance Characteristics

| Metric | Value | Notes |
|--------|-------|-------|
| LLM response time | 35–130s per question | M3 Pro 18GB, Q4_K_M quantization |
| Eval time (async) | ~27s for 5 questions | 10 concurrent DeepSeek calls |
| Eval time (sync) | ~875s for 18 questions | Sequential processing |
| API cost per eval run | $0.002–$0.008 | DeepSeek at $0.27/M input tokens |
| Response cache hit | 0ms | Avoids re-generation during development |
