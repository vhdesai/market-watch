"""Tests for multi-agent coordination."""
import pytest
from agents.research import ResearchAgent
from agents.analysis import AnalysisAgent
from agents.risk import RiskAgent
from tools.registry import ToolRegistry


class TestAgentCoordination:
    """Test that agents communicate correctly."""

    @pytest.mark.integration
    def test_research_feeds_analysis(self, mock_llm, mock_registry):
        """Research output should flow into Analysis agent."""
        research_llm = mock_llm(responses=["Final Answer: AAPL at $185, up 1.2%, volume elevated"])
        analysis_llm = mock_llm(responses=[
            'Thought: Computing technicals\nAction: compute_technicals({"symbol": "AAPL"})',
            "Final Answer: Bullish. Score: 0.72, confidence: 0.8",
        ])

        research = ResearchAgent(research_llm, mock_registry)
        analysis = AnalysisAgent(analysis_llm, mock_registry)

        research_result = research.run("Research AAPL")
        analysis_result = analysis.run("Analyze AAPL", context={"data": research_result.output})

        assert analysis_result.output is not None

    @pytest.mark.integration
    def test_risk_agent_blocks_high_drawdown(self, mock_llm, sample_config):
        """Risk agent should reject trades when drawdown exceeds limit."""
        registry = ToolRegistry()
        registry.register("check_position_size", lambda **kw: {"size_pct": 0.03})
        registry.register("check_portfolio_correlation", lambda **kw: {"correlated": False})
        registry.register("check_drawdown", lambda **kw: {"drawdown_pct": 0.12, "max_allowed": 0.10})
        registry.register("check_volatility_regime", lambda **kw: {"regime": "high", "vix": 35.0})
        registry.register("check_cooldown", lambda **kw: {"in_cooldown": False})

        llm = mock_llm(responses=[
            'Thought: Checking drawdown\nAction: check_drawdown({})',
            'Final Answer: REJECTED — Portfolio drawdown 12% exceeds 10% limit',
        ])

        agent = RiskAgent(llm, registry, sample_config)
        result = agent.run("Risk check: BUY AAPL")
        assert "REJECTED" in str(result.output).upper() or "drawdown" in str(result.output).lower()

    @pytest.mark.integration
    def test_multiple_agents_share_registry(self, mock_llm, mock_registry):
        """All agents should be able to use tools from the same registry."""
        research = ResearchAgent(mock_llm(responses=["Final Answer: Done"]), mock_registry)
        analysis = AnalysisAgent(mock_llm(responses=["Final Answer: Done"]), mock_registry)

        # Both should have tools registered
        assert "fetch_prices" in research.tools
        assert "compute_technicals" in analysis.tools
