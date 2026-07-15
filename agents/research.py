"""Research agent — autonomously gathers and prioritizes market information."""
import logging
from agents.base import BaseAgent, Tool

logger = logging.getLogger(__name__)


class ResearchAgent(BaseAgent):
    """
    Gathers data from multiple sources, decides what's relevant,
    and returns a structured research brief.
    """

    def __init__(self, llm, tools_registry):
        tools = [
            Tool(
                name="fetch_prices",
                description="Fetch OHLCV price history for a symbol. Returns DataFrame summary.",
                func=tools_registry.get("fetch_prices"),
                parameters={"symbol": "str", "period": "str (1d|5d|1mo|3mo)", "interval": "str (1m|5m|1d)"},
                registry=tools_registry,
            ),
            Tool(
                name="fetch_news",
                description="Fetch recent news headlines for a symbol.",
                func=tools_registry.get("fetch_news"),
                parameters={"symbol": "str", "max_items": "int"},
                registry=tools_registry,
            ),
            Tool(
                name="fetch_rss",
                description="Fetch financial news from RSS feeds (Bloomberg, Reuters, CNBC).",
                func=tools_registry.get("fetch_rss"),
                parameters={"category": "str (market|tech|earnings)"},
                registry=tools_registry,
            ),
            Tool(
                name="check_earnings",
                description="Check if a company has upcoming or recent earnings.",
                func=tools_registry.get("check_earnings"),
                parameters={"symbol": "str"},
                registry=tools_registry,
            ),
            Tool(
                name="get_market_summary",
                description="Get overall market context (S&P500, VIX, sector performance).",
                func=tools_registry.get("get_market_summary"),
                parameters={},
                registry=tools_registry,
            ),
        ]

        super().__init__(name="Research", llm=llm, tools=tools, max_iterations=6)

    def system_prompt(self) -> str:
        return """You are a Research Agent for a stock alert system.

Your job is to gather relevant data and return a structured research brief.

PRIORITIES:
1. Always fetch current price data first
2. Check for recent news that could move the stock
3. Look at market context (is the overall market up/down?)
4. Check for upcoming events (earnings, dividends)
5. Only fetch what's needed — don't waste API calls

OUTPUT: Return a structured summary with:
- current_price, change_pct, volume_vs_avg
- recent_news (top 3 headlines with sentiment hint)
- market_context (bullish/bearish/neutral overall)
- upcoming_events (if any)
- data_quality (confidence in the data freshness)

Use ReAct format:
Thought: <reasoning>
Action: <tool>({"args"})

When done:
Final Answer: <structured research brief>"""
