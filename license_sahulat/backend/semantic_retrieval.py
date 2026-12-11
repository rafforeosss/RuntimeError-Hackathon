
import os
import numpy as np

from sentence_transformers import SentenceTransformer
from backend.normalize import normalize_text


class MultilingualSemanticRetriever:

    def __init__(self, knowledge_base):

        self.records = knowledge_base.to_dict(
            orient="records"
        )

        self.model_name = os.getenv(
            "EMBEDDING_MODEL",
            "intfloat/multilingual-e5-small"
        )

        self.min_score = float(
            os.getenv("SEMANTIC_THRESHOLD", "0.42")
        )

        print("Loading multilingual embedding model...")
        print("Model:", self.model_name)

        self.model = SentenceTransformer(
            self.model_name,
            device="cpu"
        )

        self.model.max_seq_length = 512

        # E5 requires passage: prefix for documents.
        passages = [
            "passage: " + str(row["title"]) + "\n" +
            str(row["text"])
            for row in self.records
        ]

        print("Generating knowledge base embeddings...")

        self.passage_embeddings = self.model.encode(
            passages,
            batch_size=16,
            show_progress_bar=True,
            convert_to_numpy=True,
            normalize_embeddings=True
        )

        self.passage_embeddings = np.asarray(
            self.passage_embeddings,
            dtype=np.float32
        )

        print(
            "Embeddings generated:",
            self.passage_embeddings.shape
        )

    def search(self, query, top_k=3):

        original = str(query).strip()

        if not original:
            return []

        # Preserve the original language.
        variants = [original]

        # Also try the existing Urdu normalization.
        normalized = normalize_text(original)

        if (
            normalized
            and normalized.casefold() != original.casefold()
        ):
            variants.append(normalized)

        query_inputs = [
            "query: " + value
            for value in variants
        ]

        query_embeddings = self.model.encode(
            query_inputs,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False
        )

        query_embeddings = np.asarray(
            query_embeddings,
            dtype=np.float32
        )

        # Cosine similarity because vectors are normalized.
        all_scores = (
            query_embeddings @ self.passage_embeddings.T
        )

        # Take the best score across the query variants.
        scores = all_scores.max(axis=0)

        indices = np.argsort(scores)[::-1][:top_k]

        results = []

        for index in indices:

            record = self.records[int(index)]
            score = float(scores[index])

            results.append({
                "record": record,
                "score": score,
                "semantic_score": score
            })

        return results
