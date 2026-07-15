"""Central tool registry — all tools agents can use."""
import logging
from typing import Callable

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Registry of all available tools for agents."""

    def __init__(self):
        self._tools: dict[str, Callable] = {}

    def register(self, name: str, func: Callable):
        """Register a tool function."""
        self._tools[name] = func
        logger.debug(f"Registered tool: {name}")

    def get(self, name: str) -> Callable:
        """Get a tool function by name."""
        if name not in self._tools:
            def stub(**kwargs):
                raise NotImplementedError(f"Tool '{name}' not registered")
            return stub
        return self._tools[name]

    def list_tools(self) -> list[str]:
        return list(self._tools.keys())


def create_default_registry() -> "ToolRegistry":
    """Create registry with all standard tools."""
    from tools.market_data import fetch_prices, fetch_news, get_market_summary, check_earnings
    from tools.technical import compute_technicals, detect_pattern, compare_sector, compute_correlation
    from tools.sentiment import score_sentiment

    registry = ToolRegistry()

    # Market data tools
    registry.register("fetch_prices", fetch_prices)
    registry.register("fetch_news", fetch_news)
    registry.register("fetch_rss", lambda category="market", **kw: [])
    registry.register("get_market_summary", get_market_summary)
    registry.register("check_earnings", check_earnings)

    # Technical tools
    registry.register("compute_technicals", compute_technicals)
    registry.register("detect_pattern", detect_pattern)
    registry.register("compare_sector", compare_sector)
    registry.register("compute_correlation", compute_correlation)

    # Sentiment tools
    registry.register("score_sentiment", score_sentiment)

    return registry
