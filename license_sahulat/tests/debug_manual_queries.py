
import sys
from pathlib import Path

# Add project root to Python import path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.data_loader import load_knowledge_base
from backend.retrieval import LicenseRetriever


KB_PATH = ROOT / "data" / "license_kb.csv"

kb = load_knowledge_base(KB_PATH)

retriever = LicenseRetriever(kb)

questions = [
    "What happens if I don't pay PSID in time?",
    "International licence fee for Motorcycle + Car?"
]

for question in questions:

    print("\nQUESTION:", question)
    print("-" * 60)

    results = retriever.search(
        question,
        top_k=5
    )

    for rank, result in enumerate(results, start=1):

        record = result["record"]

        print(
            rank,
            record["id"],
            round(result["score"], 3),
            record["title"]
        )
