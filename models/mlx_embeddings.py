"""MLX embedding model for semantic memory."""
import logging
import numpy as np
from typing import Optional

logger = logging.getLogger(__name__)


class MLXEmbeddings:
    """
    Embedding model wrapper for semantic memory search.
    Uses BGE-small-en-v1.5 via sentence-transformers.
    """

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5"):
        self.model_name = model_name
        self._model = None

    def _load(self):
        """Lazy-load the embedding model."""
        if self._model is not None:
            return

        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
            logger.info(f"Embedding model loaded: {self.model_name}")
        except ImportError:
            logger.error("sentence-transformers not installed")
            raise

    def embed(self, text: str) -> np.ndarray:
        """Embed a single text string."""
        self._load()
        return self._model.encode(text, normalize_embeddings=True)

    def embed_batch(self, texts: list[str]) -> np.ndarray:
        """Embed a batch of text strings."""
        self._load()
        return self._model.encode(texts, normalize_embeddings=True, batch_size=32)

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        return 384  # BGE-small-en-v1.5 dimension
