
import os
import logging
from pathlib import Path

import gradio as gr

from backend.data_loader import load_knowledge_base
from backend.semantic_retrieval import MultilingualSemanticRetriever
from backend.retrieval import LicenseRetriever
from backend.security import install_pii_logging_filter
from frontend.ui import build_ui


logging.basicConfig(level=logging.WARNING)
install_pii_logging_filter()

BASE_DIR = Path(__file__).resolve().parent

KB_PATH = BASE_DIR / "data" / "license_kb.csv"


def main():

    knowledge_base = load_knowledge_base(KB_PATH)

    print(
        f"Knowledge passages loaded: {len(knowledge_base)}"
    )

    try:

        retriever = MultilingualSemanticRetriever(
            knowledge_base
        )

        mode = "Multilingual E5 semantic search"

    except Exception:

        logging.error(
            "Semantic model unavailable. Using TF-IDF fallback."
        )

        retriever = LicenseRetriever(
            knowledge_base
        )

        mode = "TF-IDF fallback - semantic model unavailable"

    demo = build_ui(
        retriever,
        mode_label=mode
    )

    demo.launch(
        share=True,
        server_name="127.0.0.1",
        server_port=7860
    )


if __name__ == "__main__":
    main()
