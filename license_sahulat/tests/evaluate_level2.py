
import sys
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.data_loader import load_knowledge_base
from backend.semantic_retrieval import MultilingualSemanticRetriever


kb = load_knowledge_base(
    ROOT / "data" / "license_kb.csv"
)

retriever = MultilingualSemanticRetriever(kb)

tests = pd.read_csv(
    ROOT / "data" / "test_queries.csv",
    dtype=str,
    keep_default_na=False
)


def parse_ids(value):
    return set(
        re.findall(r"L\d+", str(value).upper())
    )


total_recall = 0
total_hits = 0
total_expected = 0
evaluated = 0
no_expected = []

print("\nLEVEL 2 SEMANTIC EVALUATION")
print("=" * 60)

for index, row in tests.iterrows():

    query = row["query"]

    expected = parse_ids(
        row["expected_ids"]
    )

    results = retriever.search(
        query,
        top_k=3
    )

    retrieved = {
        item["record"]["id"]
        for item in results
    }

    top_score = (
        results[0]["score"]
        if results else 0
    )

    qid = row.get("id", f"Q{index + 1:02d}")

    print(f"\nQuestion: {qid}")
    print("Query:", query)

    print("Retrieved:")

    for item in results:
        print(
            item["record"]["id"],
            round(item["score"], 4),
            item["record"]["title"]
        )

    if expected:

        hits = expected.intersection(retrieved)

        recall = len(hits) / len(expected)

        total_recall += recall
        total_hits += len(hits)
        total_expected += len(expected)
        evaluated += 1

        print("Expected:", expected)
        print(f"Recall@3: {recall:.2f}")

    else:

        no_expected.append({
            "id": qid,
            "score": top_score,
            "type": row.get("type", "unknown")
        })

        print("Expected: No supporting passage")
        print(
            "Would pass confidence threshold:",
            top_score >= retriever.min_score
        )

print("\n" + "=" * 60)

if evaluated:

    macro = total_recall / evaluated
    micro = total_hits / total_expected

    print(f"Macro Recall@3: {macro:.2%}")
    print(f"Micro Recall@3: {micro:.2%}")
    print(f"Evaluated questions: {evaluated}")

print("\nNO-ANSWER / SPECIAL QUESTIONS")

for item in no_expected:
    print(
        item["id"],
        item["type"],
        "Max score:",
        round(item["score"], 4)
    )

print("\nCurrent confidence threshold:", retriever.min_score)
