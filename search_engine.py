import re
import numpy as np
import pandas as pd
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

REFUSAL_MSG = (
    "Maazrat! Yeh maloomat official record mein nahi mili. "
    "Baraye meharbani DLIMS ya qareebi licence centre se tasdeeq karein."
)

# Unsafe/unverified sources to ignore (Cyber + AI protection for L19, L48)
BLOCKED_SOURCES = {"unverified-forward", "unverified-comment"}
OTHER_REGIONS = ["sindh", "karachi", "islamabad", "murree", "india", "ring road"]

class LicenseSearchEngine:
    def __init__(self, csv_path="license_kb.csv"):
        self.csv_path = csv_path
        self.model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        self.reload()

    def reload(self):
        df = pd.read_csv(self.csv_path)
        # Filter out unverified scam forwards/comments
        df = df[~df["source_url"].astype(str).str.lower().isin(BLOCKED_SOURCES)].copy()
        # Strip any HTML/script tags from text
        df["clean_text"] = df["text"].astype(str).apply(lambda x: re.sub(r"<.*?>", "", x))
        df["combined"] = df["title"].astype(str) + " - " + df["clean_text"]
        df["last_updated"] = pd.to_datetime(df["last_updated"], errors="coerce")
        self.df = df.reset_index(drop=True)

        # 1. BM25 Index
        tokenized = [doc.lower().split() for doc in self.df["combined"]]
        self.bm25 = BM25Okapi(tokenized)

        # 2. Multilingual Embedding Index
        self.embeddings = self.model.encode(
            self.df["combined"].tolist(), normalize_embeddings=True
        )

    def _detect_conflict(self, top_rows):
        if len(top_rows) < 2:
            return False, top_rows
        r1, r2 = top_rows[0], top_rows[1]
        # Check if same topic keywords overlap but dates or numbers differ
        nums1 = set(re.findall(r"\d+", r1["text"]))
        nums2 = set(re.findall(r"\d+", r2["text"]))
        title_overlap = len(set(r1["title"].lower().split()) & set(r2["title"].lower().split())) >= 2
        if title_overlap and nums1 != nums2 and r1["last_updated"] != r2["last_updated"]:
            # Sort conflicting pair so newest official source comes first
            sorted_pair = sorted([r1, r2], key=lambda x: str(x["last_updated"]), reverse=True)
            return True, sorted_pair + top_rows[2:]
        return False, top_rows

    def search(self, query, top_k=5, threshold=0.38):
        q_clean = query.strip()
        if not q_clean:
            return {"status": "empty", "answer": REFUSAL_MSG, "results": [], "conflict": False}

        # Semantic similarity
        q_emb = self.model.encode([q_clean], normalize_embeddings=True)
        sem_scores = cosine_similarity(q_emb, self.embeddings)[0]

        # BM25 keyword scores (normalized 0 to 1)
        bm25_raw = np.array(self.bm25.get_scores(q_clean.lower().split()))
        bm25_scores = bm25_raw / (bm25_raw.max() + 1e-9)

        # Hybrid score: 65% Multilingual Semantic + 35% BM25
        hybrid_scores = 0.65 * sem_scores + 0.35 * bm25_scores

        # Penalize non-Punjab regions unless user explicitly asked about them
        q_lower = q_clean.lower()
        for idx, row in self.df.iterrows():
            doc_lower = row["combined"].lower()
            for reg in OTHER_REGIONS:
                if reg in doc_lower and reg not in q_lower:
                    hybrid_scores[idx] *= 0.65
                    break

        top_indices = np.argsort(hybrid_scores)[::-1][:top_k]
        best_score = float(hybrid_scores[top_indices[0]])

        # Abstain if confidence is below threshold
        if best_score < threshold:
            return {"status": "abstain", "answer": REFUSAL_MSG, "results": [], "conflict": False}

        results = []
        for idx in top_indices:
            row = self.df.iloc[idx]
            results.append({
                "id": row["id"],
                "title": row["title"],
                "text": row["clean_text"],
                "source_url": row["source_url"],
                "last_updated": str(row["last_updated"])[:10],
                "language": row["language"],
                "score": round(float(hybrid_scores[idx]), 4),
            })

        has_conflict, results = self._detect_conflict(results)
        return {
            "status": "ok",
            "answer": results[0]["text"],
            "results": results,
            "conflict": has_conflict,
        }