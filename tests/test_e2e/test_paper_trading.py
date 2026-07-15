"""End-to-end paper trading simulation tests."""
import pytest
import time
from memory.episodic import EpisodicMemory


class TestPaperTrading:
    """Simulate a paper trading session with recorded outcomes."""

    @pytest.mark.e2e
    def test_full_trading_session_lifecycle(self):
        """Simulate: trade → wait → record outcome → reflect."""
        memory = EpisodicMemory(db_path=":memory:")

        # 1. Make a trade decision
        trade_id = memory.store_trade({
            "symbol": "AAPL",
            "action": "BUY",
            "score": 0.78,
            "confidence": 0.82,
            "reasoning": "RSI oversold + MACD bullish crossover + positive earnings sentiment",
            "technical_score": 0.7,
            "sentiment_score": 0.65,
            "momentum_score": 0.5,
        })
        assert trade_id is not None

        # 2. Verify it shows as pending
        summary = memory.get_performance_summary()
        assert summary["total_trades"] == 0  # Only counts resolved trades

        # 3. Record positive outcome
        memory.record_outcome(trade_id, "win", 0.04)

        # 4. Verify performance updated
        summary = memory.get_performance_summary()
        assert summary["total_trades"] == 1
        assert summary["win_rate"] == 1.0
        assert summary["total_pnl"] == 0.04

        # 5. Reflect on the trade
        reflection = memory.store_reflection(trade_id, "Good entry on oversold bounce", 0.04)
        assert "Reflected" in reflection

    @pytest.mark.e2e
    def test_multi_trade_session_with_losses(self):
        """Simulate a session with wins and losses, check performance tracking."""
        memory = EpisodicMemory(db_path=":memory:")

        trades = [
            {"symbol": "AAPL", "action": "BUY", "score": 0.7, "confidence": 0.8,
             "reasoning": "Breakout", "technical_score": 0.8, "sentiment_score": 0.5,
             "momentum_score": 0.6, "outcome": "win", "pnl": 0.05},
            {"symbol": "NVDA", "action": "BUY", "score": 0.65, "confidence": 0.7,
             "reasoning": "Momentum", "technical_score": 0.6, "sentiment_score": 0.7,
             "momentum_score": 0.5, "outcome": "win", "pnl": 0.08},
            {"symbol": "TSLA", "action": "BUY", "score": 0.72, "confidence": 0.75,
             "reasoning": "News catalyst", "technical_score": 0.5, "sentiment_score": 0.9,
             "momentum_score": 0.4, "outcome": "loss", "pnl": -0.06},
            {"symbol": "MSFT", "action": "SELL", "score": -0.68, "confidence": 0.7,
             "reasoning": "Overbought", "technical_score": -0.7, "sentiment_score": -0.3,
             "momentum_score": -0.5, "outcome": "win", "pnl": 0.03},
        ]

        for t in trades:
            outcome = t.pop("outcome")
            pnl = t.pop("pnl")
            tid = memory.store_trade(t)
            memory.record_outcome(tid, outcome, pnl)

        summary = memory.get_performance_summary()
        assert summary["total_trades"] == 4
        assert summary["win_rate"] == 0.75  # 3/4
        assert summary["total_pnl"] == pytest.approx(0.10)
        assert summary["best_trade"] == 0.08
        assert summary["worst_trade"] == -0.06

    @pytest.mark.e2e
    def test_similar_trade_recall_for_decision_support(self):
        """Agent should be able to recall past trades for similar setups."""
        memory = EpisodicMemory(db_path=":memory:")

        # Store historical trades
        for i in range(5):
            tid = memory.store_trade({
                "symbol": "NVDA", "action": "BUY",
                "score": 0.7 + i * 0.02, "confidence": 0.75,
                "reasoning": f"Breakout pattern #{i+1} after consolidation",
                "technical_score": 0.8, "sentiment_score": 0.6, "momentum_score": 0.7,
            })
            # 4 wins, 1 loss
            outcome = "win" if i < 4 else "loss"
            pnl = 0.05 if i < 4 else -0.03
            memory.record_outcome(tid, outcome, pnl)

        # Now recall — agent checking if NVDA BUY has been profitable
        similar = memory.get_similar_trades("NVDA", "BUY", limit=10)
        assert len(similar) == 5

        wins = sum(1 for t in similar if t["outcome"] == "win")
        assert wins == 4  # 80% win rate on NVDA BUY historically
