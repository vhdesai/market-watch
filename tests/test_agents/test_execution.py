"""Execution is intentionally absent from the alerts-only agent path."""
import pytest
from agents.execution import ExecutionAgent


@pytest.mark.unit
def test_retired_execution_agent_has_no_delivery_or_trade_tools(mock_llm, mock_registry, sample_config):
    agent = ExecutionAgent(mock_llm(), mock_registry, sample_config)
    assert agent.tools == {}
    assert "cannot" in agent.system_prompt().lower()
