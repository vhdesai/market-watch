"""Risk commentary agent; deterministic policy, not this agent, gates research alerts."""
import logging
from agents.base import BaseAgent, Tool

logger = logging.getLogger(__name__)


class RiskAgent(BaseAgent):
    """
    Produces non-authoritative risk context. It cannot approve a trade or size a position.
    """

    def __init__(self, llm, tools_registry, config: dict):
        self.risk_config = config.get("risk", {})

        super().__init__(name="Risk", llm=llm, tools=[], max_iterations=1)

    def system_prompt(self) -> str:
        return """You provide research risk commentary only.

The deterministic PolicyService owns all eligibility decisions. Never approve,
reject, size, stage, or execute a trade. Report only observed volatility,
event, and cooldown indicators as structured research context.

Respond using the ReAct format:
Thought: <reasoning>
Action: <tool>({{\"args\"}})

When done:
Final Answer: <risk context only>"""
