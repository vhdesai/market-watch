"""Risk commentary cannot replace deterministic policy decisions."""
import pytest
from agents.risk import RiskAgent


@pytest.mark.unit
def test_risk_agent_has_no_position_or_approval_tools(mock_llm, mock_registry, sample_config):
    agent = RiskAgent(mock_llm(), mock_registry, sample_config)
    assert agent.tools == {}
    prompt = agent.system_prompt().lower()
    assert "never approve" in prompt
    assert "size" in prompt
