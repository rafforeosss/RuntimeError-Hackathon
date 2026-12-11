import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from backend.data_loader import load_knowledge_base
from backend.retrieval import LicenseRetriever


KB_PATH = ROOT / "data" / "license_kb.csv"

TEST_PATH = ROOT / "data" / "test_queries.csv"


def main():

    kb = load_knowledge_base(KB_PATH)

    retriever = LicenseRetriever(kb)

    tests = pd.read_csv(
        TEST_PATH,
        dtype=str,
        keep_default_na=False
    )

    total_recall = 0
    evaluated = 0

    print("\nLICENSE SAHULAT EVALUATION")
    print("=" * 55)

    for _, row in tests.iterrows():

        query = row["query"]

        expected = set(
            x.strip()
            for x in row["expected_ids"].split(";")
            if x.strip()
        )

        results = retriever.search(
            query,
            top_k=3
        )

        returned = {
            item["record"]["id"]
            for item in results
        }

        if not expected:
            continue

        hits = expected.intersection(returned)

        recall = len(hits) / len(expected)

        total_recall += recall
        evaluated += 1

        print(f"\nQuestion: {row['id']}")
        print(f"Expected: {expected}")
        print(f"Retrieved: {returned}")
        print(f"Recall: {recall:.2f}")

    if evaluated:

        average = total_recall / evaluated

        print("\n" + "=" * 55)
        print(
            f"Overall Recall@3: {average:.2%}"
        )
        print(
            f"Evaluated questions: {evaluated}"
        )


if __name__ == "__main__":
    main()