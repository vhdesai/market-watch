"""Tests for the Analysis agent."""
import pytest
from agents.analysis import AnalysisAgent


class TestAnalysisAgent:
    @pytest.mark.unit
    def test_analysis_agent_has_correct_tools(self, mock_llm, mock_registry):
        agent = AnalysisAgent(mock_llm(), mock_registry)
        assert "compute_technicals" in agent.tools
        assert "score_sentiment" in agent.tools
        assert "detect_pattern" in agent.tools
        assert "compare_sector" in agent.tools
        assert "compute_correlation" in agent.tools

    @pytest.mark.unit
    def test_analysis_produces_scored_result(self, mock_llm, mock_registry):
        llm = mock_llm(responses=[
            'Thought: Computing technicals\nAction: compute_technicals({"symbol": "AAPL"})',
            'Thought: Scoring sentiment\nAction: score_sentiment({"headlines": ["Apple beats earnings"]})',
            "Final Answer: AAPL score=+0.72, confidence=0.8, action=BUY",
        ])
        agent = AnalysisAgent(llm, mock_registry)
        result = agent.run("Analyze AAPL")
        assert result.output is not None
        assert len(result.steps) == 3

    @pytest.mark.unit
    def test_analysis_respects_iteration_limit(self, mock_llm, mock_registry):
        llm = mock_llm(responses=[
            'Thought: Need more data\nAction: compute_technicals({"symbol": "AAPL"})'
        ] * 20)
        agent = AnalysisAgent(llm, mock_registry)
        result = agent.run("Analyze AAPL")
        assert len(result.steps) <= 8
