"""Base agent implementing the ReAct (Reasoning + Acting) pattern."""
import logging
import time
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Optional
from pydantic import BaseModel, ConfigDict, ValidationError, create_model

logger = logging.getLogger(__name__)


@dataclass
class ToolCall:
    """A tool invocation by the agent."""
    name: str
    arguments: dict
    result: Any = None
    error: Optional[str] = None


class ToolInvocation(BaseModel):
    """Strict envelope for model-originated tool calls."""
    model_config = ConfigDict(extra="forbid")
    name: str
    arguments: dict[str, Any]


@dataclass
class AgentStep:
    """One step in the agent's reasoning loop."""
    thought: str
    action: Optional[ToolCall] = None
    observation: str = ""
    timestamp: float = field(default_factory=time.time)


@dataclass
class AgentResult:
    """Final result from an agent run."""
    output: Any
    steps: list[AgentStep] = field(default_factory=list)
    total_tokens: int = 0
    elapsed_seconds: float = 0.0


class Tool:
    """A callable tool that an agent can use."""

    def __init__(self, name: str, description: str, func: Callable, parameters: dict, registry=None):
        self.name = name
        self.description = description
        self.func = func
        self.parameters = parameters
        self.registry = registry
        type_map = {"str": str, "int": int, "float": float, "bool": bool, "list": list, "dict": dict}
        fields = {
            key: (type_map.get(str(spec).split()[0].split("(")[0], Any), None)
            for key, spec in parameters.items()
        }
        self.argument_model = create_model(
            f"{name.title().replace('_', '')}Arguments",
            __config__=ConfigDict(extra="forbid"),
            **fields,
        )

    def execute(self, **kwargs) -> Any:
        """Execute the tool with given arguments."""
        try:
            validated = self.argument_model.model_validate(kwargs).model_dump(exclude_none=True)
            # Resolve late so test and production registry replacements are effective.
            func = self.registry.get(self.name) if self.registry is not None else self.func
            return func(**validated)
        except Exception as e:
            logger.error(f"Tool {self.name} failed: {e}")
            raise

    def schema(self) -> dict:
        """Return tool schema for the LLM prompt."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class BaseAgent(ABC):
    """
    Base class for all agents. Implements the ReAct loop:
    1. Think — reason about the current state
    2. Act — choose and call a tool
    3. Observe — process the tool result
    4. Repeat until done or max iterations
    """

    def __init__(self, name: str, llm, tools: list[Tool], max_iterations: int = 10):
        self.name = name
        self.llm = llm
        self.tools = {t.name: t for t in tools}
        self.max_iterations = max_iterations
        self.steps: list[AgentStep] = []

    @abstractmethod
    def system_prompt(self) -> str:
        """Return the system prompt for this agent."""
        pass

    def run(self, task: str, context: dict = None) -> AgentResult:
        """Execute the ReAct loop."""
        start = time.time()
        self.steps = []
        context = context or {}

        messages = [
            {"role": "system", "content": self.system_prompt()},
            {"role": "user", "content": self._format_task(task, context)},
        ]

        for i in range(self.max_iterations):
            # Think + Act
            response = self.llm.generate(messages, tools=self._tool_schemas())

            # Parse response for thought and action
            thought, tool_call = self._parse_response(response)

            step = AgentStep(thought=thought)

            if tool_call is None:
                # Agent is done — extract final answer
                step.observation = "DONE"
                self.steps.append(step)
                break

            # Execute tool
            step.action = tool_call
            try:
                ToolInvocation(name=tool_call.name, arguments=tool_call.arguments)
                tool = self.tools[tool_call.name]
                result = tool.execute(**tool_call.arguments)
                tool_call.result = result
                step.observation = str(result)[:2000]
            except KeyError:
                step.observation = f"ERROR: Unknown tool '{tool_call.name}'"
                tool_call.error = step.observation
            except Exception as e:
                step.observation = f"ERROR: {e}"
                tool_call.error = str(e)

            self.steps.append(step)

            # Add observation to message history
            messages.append({
                "role": "assistant",
                "content": f"Thought: {thought}\nAction: {tool_call.name}({json.dumps(tool_call.arguments)})"
            })
            messages.append({"role": "user", "content": f"Observation: {step.observation}"})

        elapsed = time.time() - start
        output = self._extract_final_output()

        return AgentResult(output=output, steps=self.steps, elapsed_seconds=elapsed)

    def _tool_schemas(self) -> list[dict]:
        return [t.schema() for t in self.tools.values()]

    def _format_task(self, task: str, context: dict) -> str:
        ctx_str = "\n".join(f"- {k}: {v}" for k, v in context.items()) if context else "None"
        return f"Task: {task}\n\nContext:\n{ctx_str}"

    def _parse_response(self, response: str) -> tuple[str, Optional[ToolCall]]:
        """Parse LLM response into thought + optional tool call."""
        thought = ""
        tool_call = None

        lines = response.strip().split("\n")
        for line in lines:
            if line.startswith("Thought:"):
                thought = line[len("Thought:"):].strip()
            elif line.startswith("Action:"):
                action_str = line[len("Action:"):].strip()
                tool_call = self._parse_action(action_str)
            elif line.startswith("Final Answer:"):
                thought = line[len("Final Answer:"):].strip()
                return thought, None

        return thought, tool_call

    def _parse_action(self, action_str: str) -> Optional[ToolCall]:
        """Parse 'tool_name({"arg": "val"})' format."""
        try:
            paren_idx = action_str.index("(")
            name = action_str[:paren_idx].strip()
            args_str = action_str[paren_idx + 1:-1]
            args = json.loads(args_str) if args_str else {}
            return ToolCall(**ToolInvocation(name=name, arguments=args).model_dump())
        except (ValueError, json.JSONDecodeError, ValidationError) as e:
            logger.warning(f"Failed to parse action: {action_str} — {e}")
            return None

    def _extract_final_output(self) -> Any:
        """Extract the final output from the last step."""
        if self.steps:
            last = self.steps[-1]
            if last.action and last.action.result is not None:
                return last.action.result
            try:
                return json.loads(last.thought)
            except (TypeError, json.JSONDecodeError):
                return last.thought
        return None
