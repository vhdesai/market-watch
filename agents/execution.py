"""Compatibility shell for the retired execution role.

The alerts-only architecture intentionally exposes no execution or notification
tools to an LLM. Delivery occurs only through NotificationService after a
persisted pending-review state exists.
"""
from agents.base import BaseAgent


class ExecutionAgent(BaseAgent):
    def __init__(self, llm, tools_registry, config: dict):
        super().__init__(name="RetiredExecution", llm=llm, tools=[], max_iterations=1)

    def system_prompt(self) -> str:
        return ("This is an alerts-only research system. You have no tools and cannot "
                "place, stage, log, or send a trade. Return a research-only summary.")
