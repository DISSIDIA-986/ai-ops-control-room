"""Download and curate golden Q&A pairs from MakTek Customer Support FAQ dataset."""

import json
import sys
from pathlib import Path

import httpx

DATASET_BASE_URL = (
    "https://datasets-server.huggingface.co/rows"
    "?dataset=MakTek/Customer_support_faqs_dataset"
    "&config=default&split=train"
)
PAGE_SIZE = 100  # HF API max per request

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "data" / "golden_qa.json"

# Category keywords for classification
CATEGORY_RULES = {
    "orders": ["order", "track", "tracking", "status", "purchase", "bought"],
    "returns": ["return", "refund", "exchange", "cancel", "cancellation"],
    "payments": ["pay", "payment", "charge", "billing", "invoice", "credit card"],
    "shipping": ["ship", "shipping", "deliver", "delivery", "courier", "freight"],
    "account": ["account", "password", "login", "sign up", "profile", "register"],
    "general": ["product", "warranty", "support", "contact", "help", "store"],
}

# Target count per category
CATEGORY_TARGETS = {
    "orders": 4,
    "returns": 3,
    "payments": 3,
    "shipping": 3,
    "account": 4,
    "general": 3,
}


def classify_question(question: str) -> str:
    """Classify a question into a category based on keyword matching."""
    q_lower = question.lower()
    scores = {}
    for category, keywords in CATEGORY_RULES.items():
        scores[category] = sum(1 for kw in keywords if kw in q_lower)

    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "general"


def download_dataset() -> list[dict]:
    """Fetch all 200 dataset rows from HuggingFace Datasets Server API (paginated)."""
    print("Fetching dataset from HuggingFace...")
    all_rows = []
    offset = 0

    while True:
        url = f"{DATASET_BASE_URL}&offset={offset}&length={PAGE_SIZE}"
        resp = httpx.get(url, timeout=30.0)
        resp.raise_for_status()

        data = resp.json()
        rows = data.get("rows", [])
        if not rows:
            break
        all_rows.extend(rows)
        print(f"  Fetched {len(all_rows)}/{data.get('num_rows_total', '?')} rows")

        if len(rows) < PAGE_SIZE:
            break
        offset += PAGE_SIZE

    print(f"  Total: {len(all_rows)} rows")
    return all_rows


def curate_golden_qa(rows: list[dict]) -> list[dict]:
    """Select 20 Q&A pairs across 6 categories."""
    # Bucket all rows by category
    buckets: dict[str, list[dict]] = {cat: [] for cat in CATEGORY_TARGETS}

    seen_questions = set()
    for row in rows:
        record = row.get("row", row)
        question = record.get("question", "")
        answer = record.get("answer", "")
        if not question or not answer:
            continue

        # Deduplicate by normalized question text
        q_key = question.strip().lower()
        if q_key in seen_questions:
            continue
        seen_questions.add(q_key)

        category = classify_question(question)
        buckets[category].append({"question": question, "answer": answer})

    # Select target count from each bucket
    selected = []
    item_id = 1
    for category, target in CATEGORY_TARGETS.items():
        pool = buckets[category]
        # Pick up to target items, preferring longer answers (more informative)
        pool.sort(key=lambda x: len(x["answer"]), reverse=True)
        picked = pool[:target]

        if len(picked) < target:
            print(f"  Warning: only {len(picked)}/{target} for '{category}'")

        for item in picked:
            selected.append(
                {
                    "id": item_id,
                    "category": category,
                    "question": item["question"],
                    "expected_answer": item["answer"],
                }
            )
            item_id += 1

    return selected


def main():
    try:
        rows = download_dataset()
    except httpx.HTTPError as e:
        print(f"Error fetching dataset: {e}", file=sys.stderr)
        sys.exit(1)

    golden_qa = curate_golden_qa(rows)

    # Print summary
    from collections import Counter

    cats = Counter(item["category"] for item in golden_qa)
    print(f"\nCurated {len(golden_qa)} Q&A pairs:")
    for cat, count in sorted(cats.items()):
        print(f"  {cat}: {count}")

    # Save
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(golden_qa, indent=2, ensure_ascii=False))
    print(f"\nSaved to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
