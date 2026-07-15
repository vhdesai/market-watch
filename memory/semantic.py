"""Semantic memory — embedding-based similarity search for trade patterns."""
import logging
import numpy as np
from typing import Optional

logger = logging.getLogger(__name__)


class SemanticMemory:
    """
    Embedding-based memory for finding similar market situations.
    Uses FAISS for fast vector search.
    """

    def __init__(self, embedding_dim: int = 384, max_records: int = 10000):
        self.embedding_dim = embedding_dim
        self.max_records = max_records
        self._embeddings: list[np.ndarray] = []
        self._metadata: list[dict] = []
        self._index = None

    def _build_index(self):
        """Build FAISS index from stored embeddings."""
        if not self._embeddings:
            return
        try:
            import faiss
            self._index = faiss.IndexFlatIP(self.embedding_dim)  # Inner product
            vectors = np.array(self._embeddings, dtype=np.float32)
            faiss.normalize_L2(vectors)
            self._index.add(vectors)
        except ImportError:
            logger.warning("FAISS not installed. Falling back to brute-force search.")
            self._index = None

    def store(self, embedding: np.ndarray, metadata: dict):
        """Store an embedding with associated metadata."""
        self._embeddings.append(embedding.flatten())
        self._metadata.append(metadata)
        # Rebuild index periodically
        if len(self._embeddings) % 100 == 0:
            self._build_index()

    def search(self, query_embedding: np.ndarray, top_k: int = 5) -> list[dict]:
        """Find most similar stored embeddings."""
        if not self._embeddings:
            return []

        query = query_embedding.flatten().astype(np.float32)
        query = query / (np.linalg.norm(query) + 1e-10)

        if self._index is not None:
            try:
                import faiss
                query_2d = query.reshape(1, -1)
                faiss.normalize_L2(query_2d)
                scores, indices = self._index.search(query_2d, min(top_k, len(self._embeddings)))
                results = []
                for score, idx in zip(scores[0], indices[0]):
                    if idx >= 0:
                        results.append({**self._metadata[idx], "similarity": float(score)})
                return results
            except Exception:
                pass

        # Brute-force fallback
        vectors = np.array(self._embeddings, dtype=np.float32)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-10
        vectors_normed = vectors / norms
        similarities = vectors_normed @ query
        top_indices = np.argsort(similarities)[-top_k:][::-1]

        return [
            {**self._metadata[i], "similarity": float(similarities[i])}
            for i in top_indices
            if similarities[i] > 0.0
        ]

    def size(self) -> int:
        return len(self._embeddings)
