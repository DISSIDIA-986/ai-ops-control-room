# Evaluation Dataset Card

## Dataset: MakTek Customer Service Golden Q&A

| Field | Value |
|-------|-------|
| Name | golden_qa.json |
| Location | `data/golden_qa.json` |
| Size | 18 question-answer pairs |
| Source | HuggingFace (MakTek/customer-service-qa), curated subset |
| Format | JSON array of `{question, expected_answer, category}` objects |
| Last Updated | 2026-03-13 |

## Purpose

Serves as the ground truth for factuality evaluation of the customer service chatbot. Each Q&A pair represents a known-correct answer that the model should approximate.

## Coverage

The dataset covers the following customer service intent categories:

- Product inquiries (features, pricing, compatibility)
- Troubleshooting (common issues, error codes, reset procedures)
- Account management (billing, subscription, cancellation)
- General support (hours, contact info, return policy)
- Edge cases (out-of-scope requests, multi-turn clarification)

## Scoring Method

**Keyword Similarity**: Compares word overlap between expected answer and model response.

```
score = |expected_words ∩ response_words| / |expected_words|
```

- Score of 1.0 = all expected keywords present
- Score of 0.0 = no keyword overlap
- Threshold for drift detection: 0.7 (configurable via `EVAL_DRIFT_THRESHOLD`)

## Limitations

1. **Keyword-based**: Does not capture semantic similarity — a paraphrased correct answer may score lower than expected
2. **Fixed set**: 18 pairs may not cover all production query types
3. **English only**: No multilingual coverage
4. **No adversarial examples**: Does not test prompt injection or jailbreak resistance

## Maintenance

- Review and update quarterly or when product information changes
- Add new pairs when new product features are released
- Track dataset version in this card
