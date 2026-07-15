"""Analysis agent — evaluates signals and produces scored recommendations."""
import logging
from agents.base import BaseAgent, Tool

logger = logging.getLogger(__name__)


class AnalysisAgent(BaseAgent):
    """
    Processes research data through technical indicators and sentiment models,
    then reasons about the combined signals.
    """

    def __init__(self, llm, tools_registry):
        tools = [
            Tool(
                name="compute_technicals",
                description="Compute RSI, MACD, Bollinger, ADX, OBV, EMA for a symbol's price data.",
                func=tools_registry.get("compute_technicals"),
                parameters={"symbol": "str"},
                registry=tools_registry,
            ),
            Tool(
                name="score_sentiment",
                description="Run FinBERT sentiment model on a list of headlines. Returns -1 to +1 score.",
                func=tools_registry.get("score_sentiment"),
                parameters={"headlines": "list[str]"},
                registry=tools_registry,
            ),
            Tool(
                name="detect_pattern",
                description="Check for chart patterns (double bottom, head-shoulders, breakout).",
                func=tools_registry.get("detect_pattern"),
                parameters={"symbol": "str", "lookback_days": "int"},
                registry=tools_registry,
            ),
            Tool(
                name="compare_sector",
                description="Compare a stock's performance to its sector peers.",
                func=tools_registry.get("compare_sector"),
                parameters={"symbol": "str", "sector": "str"},
                registry=tools_registry,
            ),
            Tool(
                name="compute_correlation",
                description="Check correlation between symbol and market indices.",
                func=tools_registry.get("compute_correlation"),
                parameters={"symbol": "str", "benchmark": "str (SPY|QQQ|VIX)"},
                registry=tools_registry,
            ),
        ]

        super().__init__(name="Analysis", llm=llm, tools=tools, max_iterations=8)

    def system_prompt(self) -> str:
        return """You are an Analysis Agent for a stock alert system.

Your job is to evaluate multiple signal sources and produce a scored recommendation.

METHODOLOGY:
1. Compute technical indicators — look for convergence of signals
2. Score news sentiment — recent headlines matter more
3. Check for patterns — breakouts and reversals are high-value
4. Consider sector context — is this stock-specific or market-wide?
5. Weigh evidence and produce a final score

SCORING:
- Score range: -1.0 (strong sell) to +1.0 (strong buy)
- Confidence range: 0.0 to 1.0
- Require at least 2 agreeing signals for confidence > 0.6

OUTPUT: Return structured analysis with:
- technical_score (-1 to +1)
- sentiment_score (-1 to +1)
- pattern_signal (if any)
- overall_score (-1 to +1)
- confidence (0 to 1)
- reasoning (why this score)
- action (BUY / SELL / HOLD)

Use ReAct format. Be rigorous — false signals are costly."""
