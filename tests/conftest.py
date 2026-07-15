"""Shared test fixtures and mocks."""
import pytest
import time
from typing import Any


class MockLLM:
    """Mock LLM that returns scripted responses for testing agent logic."""

    def __init__(self, responses: list[str] = None):
        self.responses = responses or ["Final Answer: No action needed"]
        self._call_count = 0
        self.calls: list[dict] = []

    def generate(self, messages: list[dict], tools: list[dict] = None) -> str:
        idx = min(self._call_count, len(self.responses) - 1)
        self._call_count += 1
        self.calls.append({"messages": messages, "tools": tools})
        return self.responses[idx]


@pytest.fixture
def mock_llm():
    """Provides a configurable mock LLM factory."""
    return MockLLM


@pytest.fixture
def mock_registry():
    """Provides a mock tool registry with predictable outputs."""
    from tools.registry import ToolRegistry

    registry = ToolRegistry()

    registry.register("fetch_prices", lambda symbol="AAPL", **kw: {
        "symbol": symbol, "price": 185.50, "change_pct": 1.2,
        "volume": 50000000, "avg_volume": 45000000, "volume_ratio": 1.11,
        "high_52w": 199.62, "low_52w": 143.90, "data_points": 90,
    })
    registry.register("fetch_news", lambda symbol="AAPL", **kw: [
        {"title": "Apple beats Q3 earnings expectations", "publisher": "Reuters", "published": time.time()},
        {"title": "iPhone demand surges in emerging markets", "publisher": "Bloomberg", "published": time.time()},
    ])
    registry.register("fetch_rss", lambda **kw: [])
    registry.register("get_market_summary", lambda **kw: {
        "spy_change_pct": 0.75, "vix": 16.5, "market_sentiment": "bullish",
    })
    registry.register("check_earnings", lambda symbol="AAPL", **kw: {
        "symbol": symbol, "has_upcoming": False,
    })
    registry.register("compute_technicals", lambda symbol="AAPL", **kw: {
        "symbol": symbol, "rsi": 42.5, "macd_histogram": 0.35,
        "bollinger_pct": 0.45, "adx": 28.0, "ema_cross": 0.8,
        "composite_score": 0.35, "interpretation": "bullish",
    })
    registry.register("detect_pattern", lambda **kw: {"pattern": "breakout_up", "range_pct": 3.5})
    registry.register("compare_sector", lambda **kw: {"relative_strength": 2.5})
    registry.register("compute_correlation", lambda **kw: {"correlation": 0.72})
    registry.register("score_sentiment", lambda headlines=[], **kw: {
        "score": 0.65, "confidence": 0.7, "breakdown": {"positive": 3, "negative": 1, "neutral": 1},
    })
    registry.register("check_position_size", lambda **kw: {"size_pct": 0.03})
    registry.register("check_portfolio_correlation", lambda **kw: {"correlated": False})
    registry.register("check_drawdown", lambda **kw: {"drawdown_pct": 0.02, "max_allowed": 0.10})
    registry.register("check_volatility_regime", lambda **kw: {"regime": "normal", "vix": 16.5})
    registry.register("check_cooldown", lambda **kw: {"in_cooldown": False})
    registry.register("send_notification", lambda **kw: {"sent": True, "channel": "macos"})
    registry.register("send_telegram", lambda **kw: {"sent": True})
    registry.register("log_trade", lambda **kw: {"logged": True, "id": "TEST_001"})
    registry.register("schedule_followup", lambda **kw: {"scheduled": True})

    return registry


@pytest.fixture
def sample_config():
    return {
        "watchlist": [
            {"symbol": "AAPL", "name": "Apple", "sector": "tech"},
            {"symbol": "NVDA", "name": "NVIDIA", "sector": "tech"},
        ],
        "models": {
            "orchestrator": {"name": "mock", "max_tokens": 256, "temperature": 0.1},
            "reasoning": {"name": "mock", "max_tokens": 512, "temperature": 0.2},
            "sentiment": {"name": "mock", "device": "cpu"},
        },
        "agent": {"max_iterations": 5, "reflection_enabled": True, "adaptation_enabled": True},
        "data": {"poll_interval_seconds": 60, "history_days": 90, "cache_ttl_seconds": 300},
        "decision": {
            "initial_weights": {"technical": 0.4, "sentiment": 0.3, "momentum": 0.2, "memory": 0.1},
            "thresholds": {"buy_score": 0.65, "sell_score": -0.65, "confidence_min": 0.55},
        },
        "risk": {
            "max_position_pct": 0.05, "max_portfolio_risk": 0.20,
            "cooldown_minutes": 30, "max_daily_alerts": 10,
            "max_drawdown_pct": 0.10, "volatility_multiplier": 1.5,
        },
        "alerts": {"macos_notifications": True, "telegram": {"enabled": False}},
        "market_hours": {"timezone": "US/Eastern", "open": "09:30", "close": "16:00", "active_only": True},
        "memory": {"db_path": ":memory:", "max_episodic_records": 100},
    }


@pytest.fixture
def memory_db():
    """In-memory episodic memory for testing."""
    from memory.episodic import EpisodicMemory
    return EpisodicMemory(db_path=":memory:")
