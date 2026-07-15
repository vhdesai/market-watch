"""Tests for the Research agent."""
import pytest
from agents.research import ResearchAgent


class TestResearchAgent:
    @pytest.mark.unit
    def test_research_agent_has_correct_tools(self, mock_llm, mock_registry):
        agent = ResearchAgent(mock_llm(), mock_registry)
        assert "fetch_prices" in agent.tools
        assert "fetch_news" in agent.tools
        assert "get_market_summary" in agent.tools
        assert "check_earnings" in agent.tools

    @pytest.mark.unit
    def test_research_agent_produces_result(self, mock_llm, mock_registry):
        llm = mock_llm(responses=[
            'Thought: Fetching AAPL prices\nAction: fetch_prices({"symbol": "AAPL", "period": "3mo"})',
            "Final Answer: AAPL at $185.50, up 1.2% today",
        ])
        agent = ResearchAgent(llm, mock_registry)
        result = agent.run("Research AAPL", context={"focus": "all"})
        assert result.output is not None

    @pytest.mark.unit
    def test_research_respects_iteration_limit(self, mock_llm, mock_registry):
        llm = mock_llm(responses=[
            'Thought: Need data\nAction: fetch_prices({"symbol": "AAPL"})'
        ] * 20)
        agent = ResearchAgent(llm, mock_registry)
        result = agent.run("Research AAPL")
        assert len(result.steps) <= 6

    @pytest.mark.unit
    def test_research_handles_tool_error(self, mock_llm, mock_registry):
        """Research agent should handle tool errors gracefully."""
        from tools.registry import ToolRegistry
        registry = ToolRegistry()
        registry.register("fetch_prices", lambda **kw: (_ for _ in ()).throw(RuntimeError("API down")))
        registry.register("fetch_news", lambda **kw: [])
        registry.register("fetch_rss", lambda **kw: [])
        registry.register("check_earnings", lambda **kw: {})
        registry.register("get_market_summary", lambda **kw: {})

        llm = mock_llm(responses=[
            'Thought: Fetching prices\nAction: fetch_prices({"symbol": "AAPL"})',
            "Final Answer: Data unavailable due to error",
        ])
        agent = ResearchAgent(llm, registry)
        result = agent.run("Research AAPL")
        assert result.steps[0].action.error is not None
