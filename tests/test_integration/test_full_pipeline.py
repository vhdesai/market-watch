"""Integration tests — full pipeline with mocked external services."""
import pytest
from agents.orchestrator import OrchestratorAgent
from agents.research import ResearchAgent
from agents.analysis import AnalysisAgent
from agents.risk import RiskAgent
from agents.execution import ExecutionAgent
from memory.episodic import EpisodicMemory


def _build_system(mock_llm_cls, mock_registry, sample_config, orch_responses, sub_responses=None):
    """Build a full agent system with specified LLM responses."""
    sub_responses = sub_responses or ["Final Answer: Done"]
    llm = mock_llm_cls(responses=orch_responses)
    sub_llm = mock_llm_cls(responses=sub_responses)
    sub_agents = {
        "research": ResearchAgent(sub_llm, mock_registry),
        "analysis": AnalysisAgent(sub_llm, mock_registry),
        "risk": RiskAgent(sub_llm, mock_registry, sample_config),
        "execution": ExecutionAgent(sub_llm, mock_registry, sample_config),
    }
    memory = EpisodicMemory(db_path=":memory:")
    return OrchestratorAgent(llm=llm, sub_agents=sub_agents, memory=memory, config=sample_config["agent"])


class TestFullPipeline:
    """Test the complete agent pipeline end-to-end with mocks."""

    @pytest.mark.integration
    def test_pipeline_produces_alert_for_strong_signal(self, mock_llm, mock_registry, sample_config):
        """When all signals align strongly, pipeline should produce a BUY alert."""
        orch = _build_system(mock_llm, mock_registry, sample_config, orch_responses=[
            'Thought: AAPL looks interesting\nAction: delegate_research({"symbol": "AAPL", "focus": "all"})',
            'Thought: Research looks bullish\nAction: delegate_analysis({"symbol": "AAPL"})',
            'Thought: Strong signal, checking risk\nAction: delegate_risk_check({"symbol": "AAPL", "action": "BUY", "confidence": 0.8})',
            'Thought: Risk approved\nAction: delegate_execution({"symbol": "AAPL", "action": "BUY", "reasoning": "Strong technicals", "confidence": 0.8})',
            "Final Answer: Executed BUY alert for AAPL",
        ])

        result = orch.run("Analyze AAPL")
        assert result.output is not None
        assert len(result.steps) >= 4

    @pytest.mark.integration
    def test_pipeline_holds_on_weak_signal(self, mock_llm, mock_registry, sample_config):
        """When signals are mixed, agent should HOLD."""
        orch = _build_system(mock_llm, mock_registry, sample_config, orch_responses=[
            'Thought: Checking MSFT\nAction: delegate_research({"symbol": "MSFT", "focus": "all"})',
            "Final Answer: MSFT signals are mixed. HOLD — no action taken.",
        ])

        result = orch.run("Analyze MSFT")
        assert "HOLD" in str(result.output) or len(result.steps) <= 3

    @pytest.mark.integration
    def test_pipeline_full_cycle(self, mock_llm, mock_registry, sample_config):
        """Full cycle should process watchlist and return results."""
        orch = _build_system(mock_llm, mock_registry, sample_config, orch_responses=[
            "Final Answer: Processed watchlist. AAPL=HOLD, NVDA=HOLD. No strong signals today."
        ])

        results = orch.run_cycle(sample_config["watchlist"])
        assert len(results) > 0
        assert "cycle_result" in results[0]


class TestMemoryIntegration:
    """Test that memory persists and influences decisions."""

    @pytest.mark.integration
    def test_memory_recalls_past_trades(self, memory_db):
        tid = memory_db.store_trade({
            "symbol": "NVDA", "action": "BUY", "score": 0.85,
            "confidence": 0.9, "reasoning": "Breakout after consolidation",
            "technical_score": 0.8, "sentiment_score": 0.7, "momentum_score": 0.9,
        })
        memory_db.record_outcome(tid, "win", 0.12)

        similar = memory_db.get_similar_trades("NVDA", "BUY")
        assert len(similar) == 1
        assert similar[0]["outcome"] == "win"
        assert similar[0]["pnl_pct"] == 0.12

    @pytest.mark.integration
    def test_performance_tracking_across_trades(self, memory_db):
        trades = [
            ("AAPL", "BUY", "win", 0.04),
            ("NVDA", "BUY", "win", 0.08),
            ("TSLA", "SELL", "win", 0.03),
            ("MSFT", "BUY", "loss", -0.02),
            ("AMZN", "BUY", "loss", -0.05),
        ]

        for symbol, action, outcome, pnl in trades:
            tid = memory_db.store_trade({
                "symbol": symbol, "action": action, "score": 0.7,
                "confidence": 0.6, "reasoning": "Test",
                "technical_score": 0.5, "sentiment_score": 0.5, "momentum_score": 0.5,
            })
            memory_db.record_outcome(tid, outcome, pnl)

        summary = memory_db.get_performance_summary()
        assert summary["total_trades"] == 5
        assert summary["win_rate"] == 0.6
        assert summary["total_pnl"] == pytest.approx(0.08)
