import numpy as np

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.normalize import (
    normalize_text,
    normalize_query
)


class LicenseRetriever:

    def __init__(self, knowledge_base):

        self.records = knowledge_base.to_dict("records")

        self.documents = [
            normalize_text(
                f"{row['title']} {row['title']} "
                f"{row['text']} {row['language']}"
            )
            for row in self.records
        ]

        self.word_vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            token_pattern=r"(?u)\b\w+\b",
            sublinear_tf=True
        )

        self.char_vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            min_df=1,
            sublinear_tf=True
        )

        self.word_matrix = (
            self.word_vectorizer.fit_transform(
                self.documents
            )
        )

        self.char_matrix = (
            self.char_vectorizer.fit_transform(
                self.documents
            )
        )

    def search(self, query, top_k=5):

        query = normalize_query(query)

        if not query:
            return []

        word_query = self.word_vectorizer.transform(
            [query]
        )

        char_query = self.char_vectorizer.transform(
            [query]
        )

        word_scores = cosine_similarity(
            word_query,
            self.word_matrix
        ).ravel()

        char_scores = cosine_similarity(
            char_query,
            self.char_matrix
        ).ravel()

        # Combine both similarity scores
        combined_scores = (
            0.55 * word_scores +
            0.45 * char_scores
        )

        indices = np.argsort(
            combined_scores
        )[::-1][:top_k]

        results = []

        for index in indices:

            results.append({
                "record": self.records[int(index)],
                "score": float(combined_scores[index]),
                "word_score": float(word_scores[index]),
                "char_score": float(char_scores[index])
            })

        return results