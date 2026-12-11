
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.data_loader import load_knowledge_base
from backend.semantic_retrieval import MultilingualSemanticRetriever


kb = load_knowledge_base(
    ROOT / "data" / "license_kb.csv"
)

retriever = MultilingualSemanticRetriever(kb)

questions = [
    "What happens if I don't pay PSID in time?",
    "International licence fee for Motorcycle + Car?",
    "موٹر سائیکل کا لائسنس کیسے حاصل کریں؟",
    "لائسنس کی تجدید کی فیس کتنی ہے؟",
    "learner permit ke liye kitni fees hai?",
    "If I fail my road test, when can I take it again?"
]

for question in questions:

    print("\nQUESTION:", question)
    print("-" * 65)

    results = retriever.search(
        question,
        top_k=3
    )

    for rank, result in enumerate(results, start=1):

        record = result["record"]

        print(
            rank,
            record["id"],
            round(result["score"], 4),
            record["title"]
        )
