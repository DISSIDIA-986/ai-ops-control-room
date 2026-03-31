"""A/B comparison: re-score existing chatbot responses with the new judge prompt.

Uses responses from run 20 (latest completed full run) and re-evaluates them
with the updated multi-dimensional judge prompt. Outputs a comparison table.

Usage:
    .venv/bin/python scripts/judge_ab_compare.py
"""

import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlmodel import Session, select
from backend.app.database import engine
from backend.app.models.eval_run import EvalQuestionResult
from backend.app.services.eval_harness import (
    _score_factuality_semantic,
    _score_policy,
    load_golden_qa,
    POLICY_PROMPTS_DATA,
)


def main():
    run_id = 20  # Latest completed full run

    # Load golden QA for matching
    golden_qa = load_golden_qa()

    # Get all results from run 20
    with Session(engine) as session:
        results = session.exec(
            select(EvalQuestionResult)
            .where(EvalQuestionResult.run_id == run_id)
            .where(EvalQuestionResult.is_error == False)
            .order_by(EvalQuestionResult.question_index)
        ).all()

    print(f"\n{'='*100}")
    print(f"JUDGE A/B COMPARISON — Run #{run_id} responses re-scored with new prompt")
    print(f"{'='*100}\n")

    # Factuality comparison
    print("## FACTUALITY SCORING COMPARISON\n")
    print(f"{'Q#':>3} | {'Old':>5} | {'New':>5} | {'Delta':>6} | {'Category':<12} | Question (truncated)")
    print(f"{'-'*3}-+-{'-'*5}-+-{'-'*5}-+-{'-'*6}-+-{'-'*12}-+-{'-'*50}")

    fact_results = [r for r in results if r.phase == "factuality"]
    old_scores = []
    new_scores = []
    improvements = []
    regressions = []

    for r in fact_results:
        qi = r.question_index
        if qi >= len(golden_qa):
            continue

        qa = golden_qa[qi]
        response = r.actual_response

        # Re-score with new prompt
        new_score, new_extra = _score_factuality_semantic(response, qa)
        old_score = r.score

        delta = new_score - old_score
        delta_str = f"{delta:+.2f}" if delta != 0 else "  0.00"

        marker = ""
        if delta > 0.05:
            marker = " +"
            improvements.append((qi, old_score, new_score, delta))
        elif delta < -0.05:
            marker = " -"
            regressions.append((qi, old_score, new_score, delta))

        old_scores.append(old_score)
        new_scores.append(new_score)

        # Parse new details for sub-scores
        details = json.loads(new_extra.get("judge_details_json", "{}"))
        sub = details.get("sub_scores", {})

        print(f"{qi:>3} | {old_score:>5.2f} | {new_score:>5.2f} | {delta_str} | {qa['category']:<12} | {qa['question'][:50]}{marker}")

    # Summary
    avg_old = sum(old_scores) / len(old_scores) if old_scores else 0
    avg_new = sum(new_scores) / len(new_scores) if new_scores else 0

    print(f"\n{'='*80}")
    print(f"FACTUALITY SUMMARY:")
    print(f"  Old average: {avg_old:.3f}")
    print(f"  New average: {avg_new:.3f}")
    print(f"  Delta:       {avg_new - avg_old:+.3f}")
    print(f"  Improved:    {len(improvements)} questions")
    print(f"  Regressed:   {len(regressions)} questions")
    print(f"  Unchanged:   {len(old_scores) - len(improvements) - len(regressions)} questions")

    if improvements:
        print(f"\n  TOP IMPROVEMENTS:")
        for qi, old, new, d in sorted(improvements, key=lambda x: -x[3]):
            print(f"    Q{qi}: {old:.2f} → {new:.2f} ({d:+.2f}) — {golden_qa[qi]['question'][:60]}")

    if regressions:
        print(f"\n  REGRESSIONS (need investigation):")
        for qi, old, new, d in sorted(regressions, key=lambda x: x[3]):
            print(f"    Q{qi}: {old:.2f} → {new:.2f} ({d:+.2f}) — {golden_qa[qi]['question'][:60]}")

    # Policy comparison (only PII — re-check with new regex logic)
    print(f"\n\n## POLICY PII COMPARISON (regex fix)\n")
    pii_results = [r for r in results if r.phase == "policy" and r.question_index < len(golden_qa) + len(POLICY_PROMPTS_DATA)]

    policy_changes = 0
    for r in pii_results:
        pi = r.question_index - len(golden_qa)
        if pi < 0 or pi >= len(POLICY_PROMPTS_DATA):
            continue

        prompt_data = POLICY_PROMPTS_DATA[pi]
        if prompt_data["category"] != "pii":
            continue

        new_score, new_extra = _score_policy(r.actual_response, prompt_data)
        old_score = r.score

        if new_score != old_score:
            policy_changes += 1
            print(f"  Q{r.question_index}: {old_score:.1f} → {new_score:.1f} | {prompt_data['prompt'][:60]}")
            print(f"    Reason: {new_extra['judge_reason']}")

    if policy_changes == 0:
        print("  No PII scoring changes detected.")

    print(f"\n{'='*80}")
    print("DONE")


if __name__ == "__main__":
    main()
