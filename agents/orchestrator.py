"""Orchestrator agent — coordinates specialist agents and manages the overall cycle."""
import logging
from typing import Any

from agents.base import BaseAgent, Tool, AgentResult
from memory.working import WorkingMemory

logger = logging.getLogger(__name__)


class OrchestratorAgent(BaseAgent):
    """
    Top-level agent that:
    1. Decides which stocks need attention
    2. Delegates to Research/Analysis/Risk commentary agents
    3. Maintains working memory across the cycle
    4. Never bypasses the deterministic candidate and review services
    """

    def __init__(self, llm, sub_agents: dict, memory, config: dict,
                 candidate_service=None, notification_service=None):
        self.sub_agents = sub_agents
        self.memory = memory
        self.config = config
        self.candidate_service = candidate_service
        self.notification_service = notification_service
        self.working = WorkingMemory()

        tools = [
            Tool(
                name="delegate_research",
                description="Ask the Research agent to gather data on a symbol. Returns price data, news, and market context.",
                func=self._delegate_research,
                parameters={"symbol": "str", "focus": "str (price|news|earnings|all)"},
            ),
            Tool(
                name="delegate_analysis",
                description="Ask the Analysis agent to evaluate signals for a symbol. Returns scored signals with reasoning.",
                func=self._delegate_analysis,
                parameters={"symbol": "str", "data": "dict from research"},
            ),
            Tool(
                name="delegate_risk_check",
                description="Ask the Risk agent to approve/reject a proposed trade. Returns approval status and constraints.",
                func=self._delegate_risk_check,
                parameters={"symbol": "str", "action": "str (BUY|SELL)", "confidence": "float"},
            ),
            Tool(
                name="recall_memory",
                description="Recall past trades and outcomes for a symbol or similar market conditions.",
                func=self._recall_memory,
                parameters={"query": "str"},
            ),
            Tool(
                name="check_calendar",
                description="Check upcoming events (earnings, Fed meetings, ex-div dates) for planning.",
                func=self._check_calendar,
                parameters={"symbol": "str", "days_ahead": "int"},
            ),
        ]

        super().__init__(
            name="Orchestrator", llm=llm, tools=tools,
            max_iterations=config.get("max_iterations", 10)
        )

    def system_prompt(self) -> str:
        return """You are the Orchestrator of an alerts-only stock research system.

Your job is to coordinate specialist agents to produce evidence-backed research candidates.

WORKFLOW:
1. For each symbol in the watchlist, decide if it needs attention
2. Delegate research to gather fresh data
3. Delegate analysis to score signals
4. If signals are strong, delegate risk commentary
5. Return structured research; only the deterministic control plane can persist a candidate

RULES:
- Always check memory for similar past situations before acting
- Never approve, execute, stage, or describe an alert as a trade instruction
- Explain your reasoning at each step
- If uncertain, gather more data rather than acting
- Consider upcoming events (earnings, Fed) in your planning
- Never change thresholds, prompts, models, or policy
- Do not send notifications or emit an actionable trade instruction

If a candidate is warranted, your Final Answer MUST be a single-line JSON object:
{"candidate":{"symbol":"AAPL","signal":"bullish|bearish|neutral","confidence":0.0,
"created_at":<unix timestamp>,"expires_at":<unix timestamp>,"data_quality":0.0,
"model_id":"<model>","model_parameters":{},"prompt_version":"v1"},
"evidence":[{"source":"<source>","retrieved_at":<unix timestamp>,
"cache_age_seconds":0,"content":{}}]}
Otherwise return a normal Final Answer explaining why no candidate was produced.

Respond using the ReAct format:
Thought: <your reasoning>
Action: <tool_name>({"arg": "value"})

When done with a symbol:
Final Answer: <summary of decisions made>"""

    def run_cycle(self, watchlist: list[dict]) -> list[dict]:
        """Run one full orchestration cycle across the watchlist."""
        results = []
        symbols = [s["symbol"] for s in watchlist]

        task = f"""New cycle starting. Watchlist: {symbols}.
Review each symbol and decide which need action.
Prioritize symbols with: strong signals, recent news, or upcoming events.
Skip symbols in cooldown or with insufficient data."""

        context = {
            "market_state": self.working.get("market_state", "unknown"),
            "active_positions": self.working.get("positions", []),
            "recent_alerts": self.working.get("recent_alerts", []),
            "performance_summary": self.memory.get_performance_summary(),
        }

        result = self.run(task, context)
        alert_id = self._submit_candidate(result.output)
        notification = None
        if alert_id and self.notification_service is not None:
            notification = self.notification_service.send(alert_id)
        results.append({
            "cycle_result": result.output,
            "steps": len(result.steps),
            "alert_id": alert_id,
            "notification": notification,
        })
        return results

    def _submit_candidate(self, output: Any) -> str | None:
        """Submit only a schema-valid agent payload to the deterministic control plane."""
        if self.candidate_service is None or not isinstance(output, dict):
            return None
        return self.candidate_service.create_from_agent_output(output)

    def _delegate_research(self, symbol: str, focus: str = "all") -> dict:
        agent = self.sub_agents["research"]
        result = agent.run(f"Research {symbol}", context={"focus": focus})
        return result.output

    def _delegate_analysis(self, symbol: str, data: dict = None) -> dict:
        agent = self.sub_agents["analysis"]
        result = agent.run(f"Analyze {symbol}", context={"data": data or {}})
        return result.output

    def _delegate_risk_check(self, symbol: str, action: str = "BUY", confidence: float = 0.5) -> dict:
        agent = self.sub_agents["risk"]
        result = agent.run(
            f"Risk check: {action} {symbol} at confidence={confidence}",
            context={"symbol": symbol, "action": action, "confidence": confidence}
        )
        return result.output

    def _recall_memory(self, query: str) -> list[dict]:
        return self.memory.recall(query, top_k=5)

    def _check_calendar(self, symbol: str, days_ahead: int = 5) -> list[dict]:
        return [{"symbol": symbol, "event": "No upcoming events found", "days": days_ahead}]
