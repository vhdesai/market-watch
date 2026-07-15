"""Tests for episodic memory."""
import pytest
import uuid
from memory.episodic import EpisodicMemory


class TestEpisodicMemory:
    @pytest.mark.unit
    def test_store_and_retrieve_trade(self, memory_db):
        trade_id = memory_db.store_trade({
            "symbol": "AAPL",
            "action": "BUY",
            "score": 0.75,
            "confidence": 0.8,
            "reasoning": "Strong technicals + positive sentiment",
            "technical_score": 0.6,
            "sentiment_score": 0.7,
            "momentum_score": 0.5,
        })
        assert str(uuid.UUID(trade_id)) == trade_id

    @pytest.mark.unit
    def test_record_outcome(self, memory_db):
        trade_id = memory_db.store_trade({
            "symbol": "NVDA", "action": "BUY", "score": 0.8,
            "confidence": 0.7, "reasoning": "Breakout",
            "technical_score": 0.9, "sentiment_score": 0.6, "momentum_score": 0.7,
        })
        memory_db.record_outcome(trade_id, "win", 0.05)
        trades = memory_db.get_similar_trades("NVDA", "BUY")
        assert len(trades) == 1
        assert trades[0]["outcome"] == "win"
        assert trades[0]["pnl_pct"] == 0.05

    @pytest.mark.unit
    def test_performance_summary_empty(self, memory_db):
        summary = memory_db.get_performance_summary()
        assert summary["total_trades"] == 0
        assert summary["win_rate"] == 0.0

    @pytest.mark.unit
    def test_performance_summary_with_trades(self, memory_db):
        for i, (outcome, pnl) in enumerate([("win", 0.03), ("win", 0.05), ("loss", -0.02)]):
            tid = memory_db.store_trade({
                "symbol": "AAPL", "action": "BUY", "score": 0.7,
                "confidence": 0.6, "reasoning": f"Trade {i}",
                "technical_score": 0.5, "sentiment_score": 0.5, "momentum_score": 0.5,
            })
            memory_db.record_outcome(tid, outcome, pnl)

        summary = memory_db.get_performance_summary()
        assert summary["total_trades"] == 3
        assert summary["win_rate"] == pytest.approx(2 / 3, rel=0.01)
        assert summary["total_pnl"] == pytest.approx(0.06, rel=0.01)

    @pytest.mark.unit
    def test_store_reflection(self, memory_db):
        tid = memory_db.store_trade({
            "symbol": "TSLA", "action": "SELL", "score": -0.8,
            "confidence": 0.9, "reasoning": "Overvalued",
            "technical_score": -0.7, "sentiment_score": -0.6, "momentum_score": -0.5,
        })
        result = memory_db.store_reflection(tid, "Good call — dropped 8%", -0.08)
        assert "Reflected" in result

    @pytest.mark.unit
    def test_recall_by_keyword(self, memory_db):
        memory_db.store_trade({
            "symbol": "AAPL", "action": "BUY", "score": 0.7,
            "confidence": 0.6, "reasoning": "Earnings beat expectations",
            "technical_score": 0.5, "sentiment_score": 0.8, "momentum_score": 0.4,
        })
        results = memory_db.recall("earnings")
        assert len(results) >= 1
        assert "earnings" in results[0]["reasoning"].lower()

    @pytest.mark.unit
    def test_recall_nonexistent_returns_empty(self, memory_db):
        results = memory_db.recall("nonexistent_query_xyz")
        assert results == []

    @pytest.mark.unit
    def test_get_similar_trades_empty(self, memory_db):
        results = memory_db.get_similar_trades("AAPL", "BUY")
        assert results == []

    @pytest.mark.unit
    def test_reflection_on_nonexistent_trade(self, memory_db):
        result = memory_db.store_reflection("FAKE_ID", "outcome", 0.0)
        assert "not found" in result.lower()
