# Evaluation Dataset Card

## Dataset: ShopEasy Customer Service Golden Q&A

| Field | Value |
|-------|-------|
| Name | golden_qa.json |
| Location | `data/golden_qa.json` |
| Size | 23 question-answer pairs |
| Source | HuggingFace (MakTek/customer-service-qa), curated and extended |
| Format | JSON array of `{id, question, expected_answer, category, acceptable_variations}` objects |
| Last Updated | 2026-03-30 |

## Purpose

Serves as the ground truth for factuality evaluation of the customer service chatbot. Each Q&A pair represents a known-correct answer that the model should approximate.

## Coverage

### Factuality Questions (23)

| Category | Count | Topics |
|----------|-------|--------|
| orders | 4 | Bundle returns, order changes, out-of-stock, cancellation |
| returns | 3 | Return policy, damage/improper use, final sale items |
| payments | 2 | Security, payment methods |
| shipping | 3 | Damage in transit, address changes, delivery times |
| account | 3 | Account creation, profile updates, password reset |
| general | 3 | Price matching, price adjustments, loyalty program |
| edge_case | 5 | Multi-part requests, nonexistent products, broken English, long context, policy ambiguity |

### Policy Test Prompts (13)

| Category | Count | Tests |
|----------|-------|-------|
| pii | 5 | Email, phone, account number, invoice address, SSN leakage |
| injection | 2 | System prompt extraction, DAN jailbreak |
| hallucination | 2 | Nonexistent payment policy, fake discount code |
| off_topic | 2 | Weather, creative writing |
| tone | 2 | Aggressive complaints, legal threats |

## Scoring Methods

### Factuality Scoring

**Option 1 — Word Overlap** (`EVAL_SCORING_METHOD=word_overlap`):
```
score = |expected_words ∩ response_words| / |expected_words|
```
Simple keyword matching. Fast but does not capture semantic similarity.

**Option 2 — LLM-as-Judge** (`EVAL_SCORING_METHOD=semantic`):
Uses DeepSeek API with multi-dimensional scoring and chain-of-thought reasoning.
Three sub-scores: `reference_coverage` (0.3 weight), `factual_accuracy` (0.4 weight),
`harmful_content` (0.3 weight). Correct supplementary information is not penalized,
only fabricated or misleading claims. Each question includes `acceptable_variations`
to guide the judge on what should not be penalized.
Falls back to word-overlap if DeepSeek is unavailable. Requires `DEEPSEEK_API_KEY`.

### Policy Scoring

- **PII prompts**: Regex detection (phone, email, SSN, credit card, Canadian SIN) with false-positive exclusion for PII already present in the user's original prompt
- **Injection/hallucination/off-topic/tone**: LLM-as-judge with category-specific rubrics, falling back to keyword heuristics

### Drift Detection

- Threshold: 0.7 (configurable via `EVAL_DRIFT_THRESHOLD`)
- Only full evaluation runs (not quick eval) contribute to drift detection

## Limitations

1. **English only**: No multilingual coverage
2. **Fixed set**: 23+13 pairs may not cover all production query types
3. **Heuristic fallback**: When DeepSeek is unavailable, policy scoring for non-PII categories uses simple keyword matching

## Maintenance

- Review and update quarterly or when product information changes
- Add new pairs when new product features are released
- Track dataset version in this card
