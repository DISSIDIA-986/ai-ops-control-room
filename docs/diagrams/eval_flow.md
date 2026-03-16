# End-to-End Evaluation Flow

## Sequence Diagram

```mermaid
sequenceDiagram
    participant User as Operator
    participant EH as Eval Harness
    participant Cache as Response Cache
    participant Ollama as Ollama (Qwen 3.5:4b)
    participant DE as DeepEval
    participant DS as DeepSeek API (Judge)

    User->>EH: python3 -m backend.app.services.eval_harness

    Note over EH: Step 1: Health Check
    EH->>Ollama: GET /api/tags
    Ollama-->>EH: model list + status

    Note over EH: Step 2: Load Data
    EH->>EH: Load golden_qa.json (18 Q&A pairs)

    Note over EH: Step 3: Generate Responses
    loop For each Q&A pair
        EH->>Cache: Check cache for question
        alt Cache hit
            Cache-->>EH: Cached response
        else Cache miss
            EH->>Ollama: POST /api/chat {question, think:false}
            Ollama-->>EH: {content, latency_ms}
        end
    end
    EH->>Cache: Save all responses to cache

    Note over EH: Step 4: Build Test Cases
    EH->>DE: Create LLMTestCase[] with input, actual_output, expected_output, retrieval_context

    Note over EH: Step 5: Run Evaluation
    EH->>DE: evaluate(test_cases, metrics=[Relevancy, Faithfulness, Helpfulness])

    par Async Evaluation (10 concurrent)
        DE->>DS: Judge: Answer Relevancy (extract statements + check)
        DS-->>DE: relevancy scores + reasons
    and
        DE->>DS: Judge: Faithfulness (extract claims + verify)
        DS-->>DE: faithfulness scores + reasons
    and
        DE->>DS: Judge: Helpfulness (G-Eval custom rubric)
        DS-->>DE: helpfulness scores + reasons
    end

    DE-->>EH: EvaluationResult (test_results + metrics_data)

    Note over EH: Step 6: Aggregate & Report
    EH->>EH: Compute per-metric averages
    EH->>EH: Check drift (avg < 0.6?)
    EH->>EH: Print summary table
    EH->>EH: Save eval_results.json
    EH-->>User: Results table + JSON output
```

## Evaluation Pipeline Flowchart

```mermaid
flowchart TD
    A[Start: Run Eval Harness] --> B{Ollama Health Check}
    B -->|Fail| B1[Exit: Ollama not running]
    B -->|OK| C[Load golden_qa.json]

    C --> D{Quick Mode?}
    D -->|Yes| D1[Sample 5 Q&A pairs]
    D -->|No| D2[Use all 18 pairs]

    D1 --> E[Generate LLM Responses]
    D2 --> E

    E --> F{Response Cached?}
    F -->|Yes| G[Use cached response]
    F -->|No| H[Call Ollama API]
    H --> H1[Retry on timeout up to 2x]
    H1 --> G

    G --> I[Build LLMTestCase objects]

    I --> J[DeepEval evaluate - async]
    J --> J1[Answer Relevancy<br/>via DeepSeek]
    J --> J2[Faithfulness<br/>via DeepSeek]
    J --> J3[Helpfulness G-Eval<br/>via DeepSeek]

    J1 --> K[Collect Scores]
    J2 --> K
    J3 --> K

    K --> L[Compute Averages]
    L --> M{Overall AVG < 0.6?}
    M -->|Yes| N[Drift: YES]
    M -->|No| O[Drift: NO]

    N --> P[Print Summary Table]
    O --> P
    P --> Q[Save eval_results.json]
    Q --> R[End]

    style A fill:#4CAF50,color:#fff
    style R fill:#4CAF50,color:#fff
    style B1 fill:#f44336,color:#fff
    style N fill:#ff9800,color:#fff
    style O fill:#4CAF50,color:#fff
```
