"""Tests for semantic memory."""
import pytest
import numpy as np
from memory.semantic import SemanticMemory


class TestSemanticMemory:
    @pytest.mark.unit
    def test_store_and_retrieve(self):
        mem = SemanticMemory(embedding_dim=4)
        embedding = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        mem.store(embedding, {"trade_id": "test_1", "symbol": "AAPL"})
        assert mem.size() == 1

    @pytest.mark.unit
    def test_search_finds_similar(self):
        mem = SemanticMemory(embedding_dim=4)
        mem.store(np.array([1.0, 0.0, 0.0, 0.0]), {"id": "a"})
        mem.store(np.array([0.0, 1.0, 0.0, 0.0]), {"id": "b"})
        mem.store(np.array([0.9, 0.1, 0.0, 0.0]), {"id": "c"})

        # Query similar to 'a' and 'c'
        query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        results = mem.search(query, top_k=2)

        assert len(results) == 2
        ids = [r["id"] for r in results]
        assert "a" in ids  # Most similar

    @pytest.mark.unit
    def test_search_empty_memory(self):
        mem = SemanticMemory(embedding_dim=4)
        query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        results = mem.search(query, top_k=5)
        assert results == []

    @pytest.mark.unit
    def test_search_respects_top_k(self):
        mem = SemanticMemory(embedding_dim=4)
        for i in range(10):
            vec = np.zeros(4, dtype=np.float32)
            vec[i % 4] = 1.0
            mem.store(vec, {"id": str(i)})

        query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        results = mem.search(query, top_k=3)
        assert len(results) <= 3
