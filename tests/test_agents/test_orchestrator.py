"""Tests for the Orchestrator agent."""
import pytest
from agents.orchestrator import OrchestratorAgent
from agents.research import ResearchAgent
from agents.analysis import AnalysisAgent
from agents.risk import RiskAgent
from agents.execution import ExecutionAgent
from memory.episodic import EpisodicMemory


def _make_orchestrator(mock_llm_cls, mock_registry, sample_config, responses=None):
    """Helper to build an orchestrator with mocked sub-agents."""
    responses = responses or ["Final Answer: No action needed"]
    llm = mock_llm_cls(responses=responses)
    sub_agent_llm = mock_llm_cls(responses=["Final Answer: Done"])
    sub_agents = {
        "research": ResearchAgent(sub_agent_llm, mock_registry),
        "analysis": AnalysisAgent(sub_agent_llm, mock_registry),
        "risk": RiskAgent(sub_agent_llm, mock_registry, sample_config),
        "execution": ExecutionAgent(sub_agent_llm, mock_registry, sample_config),
    }
    memory = EpisodicMemory(db_path=":memory:")
    return OrchestratorAgent(llm=llm, sub_agents=sub_agents, memory=memory, config=sample_config["agent"])


class TestOrchestratorAgent:
    """Test the orchestrator's coordination logic."""

    @pytest.mark.unit
    def test_orchestrator_initializes_with_tools(self, mock_llm, mock_registry, sample_config):
        orch = _make_orchestrator(mock_llm, mock_registry, sample_config)
        assert "delegate_research" in orch.tools
        assert "delegate_analysis" in orch.tools
        assert "delegate_risk_check" in orch.tools
        assert "recall_memory" in orch.tools
        assert "delegate_execution" not in orch.tools
        assert "adjust_strategy" not in orch.tools

    @pytest.mark.unit
    def test_orchestrator_respects_max_iterations(self, mock_llm, mock_registry, sample_config):
        responses = [
            'Thought: I need more data\nAction: delegate_research({"symbol": "AAPL", "focus": "all"})'
        ] * 20

        config = {**sample_config, "agent": {**sample_config["agent"], "max_iterations": 3}}
        orch = _make_orchestrator(mock_llm, mock_registry, config, responses=responses)
        result = orch.run("Test task")
        assert len(result.steps) <= 3

    @pytest.mark.unit
    def test_orchestrator_delegates_to_research(self, mock_llm, mock_registry, sample_config):
        responses = [
            'Thought: Need to research AAPL\nAction: delegate_research({"symbol": "AAPL", "focus": "all"})',
            "Final Answer: Research complete for AAPL",
        ]
        orch = _make_orchestrator(mock_llm, mock_registry, sample_config, responses=responses)
        result = orch.run("Research AAPL")
        assert len(result.steps) >= 1

    @pytest.mark.unit
    def test_orchestrator_final_answer_stops_loop(self, mock_llm, mock_registry, sample_config):
        responses = ["Final Answer: Nothing to do today"]
        orch = _make_orchestrator(mock_llm, mock_registry, sample_config, responses=responses)
        result = orch.run("Check watchlist")
        assert len(result.steps) == 1
        assert result.output == "Nothing to do today"


class TestOrchestratorCycle:
    """Test the full orchestration cycle."""

    @pytest.mark.unit
    def test_run_cycle_returns_results(self, mock_llm, mock_registry, sample_config):
        orch = _make_orchestrator(
            mock_llm, mock_registry, sample_config,
            responses=["Final Answer: Cycle complete. No strong signals."]
        )
        results = orch.run_cycle(sample_config["watchlist"])
        assert len(results) > 0
        assert "cycle_result" in results[0]

    @pytest.mark.unit
    def test_run_cycle_includes_step_count(self, mock_llm, mock_registry, sample_config):
        orch = _make_orchestrator(
            mock_llm, mock_registry, sample_config,
            responses=["Final Answer: Done"]
        )
        results = orch.run_cycle(sample_config["watchlist"])
        assert "steps" in results[0]
        assert results[0]["steps"] >= 1
