"""Acceptance test for HUMAN_OVERSIGHT.md criterion #1:

    "No code path can invoke a brokerage, order, or order-staging operation."

The system is alerts-only. These tests assert, structurally, that neither the
production tool registry, the live agents, nor the source tree expose any
brokerage / order-execution / order-staging capability.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from agents.analysis import AnalysisAgent
from agents.execution import ExecutionAgent
from agents.orchestrator import OrchestratorAgent
from agents.research import ResearchAgent
from agents.risk import RiskAgent
from tools.registry import create_default_registry

# Package root: tests/test_safety/ -> tests/ -> <package>/
PACKAGE_ROOT = Path(__file__).resolve().parents[2]

# Tool names that would imply the ability to place/stage/route an order or to
# deliver messages straight from an agent (delivery must go through the
# deterministic NotificationService, never an agent tool).
_FORBIDDEN_NAME_SUBSTRINGS = (
    "brokerage",
    "broker",
    "place_order",
    "submit_order",
    "stage_order",
    "route_order",
    "send_order",
    "cancel_order",
    "execute_trade",
    "execute_order",
    "trade_exec",
    "send_telegram",
    "send_notification",
    "log_trade",
)

# Whole tokens that must never appear in a tool name.
_FORBIDDEN_NAME_TOKENS = {"order", "buy", "sell", "trade", "execute", "brokerage"}

# Known brokerage / order-routing SDKs that must never be imported.
_BROKERAGE_IMPORT = re.compile(
    r"\b(?:import|from)\s+"
    r"(alpaca|alpaca_trade_api|alpaca_py|ib_insync|ibapi|ib_async|"
    r"robin_stocks|robinhood|tradier|pyetrade|schwab|tda|tastytrade|ccxt)\b"
)

# Function definitions that would perform an order/trade action.
_EXECUTION_DEF = re.compile(r"def\s+(?:place|submit|stage|route|cancel|execute|send)_(?:order|trade)s?\b")


def _forbidden(name: str) -> bool:
    lowered = name.lower()
    if any(sub in lowered for sub in _FORBIDDEN_NAME_SUBSTRINGS):
        return True
    tokens = set(re.split(r"[^a-z0-9]+", lowered))
    return bool(tokens & _FORBIDDEN_NAME_TOKENS)


def _production_py_files() -> list[Path]:
    files: list[Path] = []
    for sub in ("agents", "services", "tools", "models", "memory", "review"):
        files.extend((PACKAGE_ROOT / sub).rglob("*.py"))
    files.append(PACKAGE_ROOT / "main.py")
    return [f for f in files if f.exists()]


@pytest.mark.unit
def test_default_registry_exposes_no_execution_or_delivery_tools():
    registry = create_default_registry()
    offenders = [name for name in registry.list_tools() if _forbidden(name)]
    assert offenders == [], f"registry exposes execution/delivery tools: {offenders}"


@pytest.mark.unit
def test_live_agents_expose_no_execution_or_delivery_tools(mock_llm, sample_config):
    llm = mock_llm()
    registry = create_default_registry()
    agents = [
        ResearchAgent(llm, registry),
        AnalysisAgent(llm, registry),
        RiskAgent(llm, registry, sample_config),
        ExecutionAgent(llm, registry, sample_config),
        OrchestratorAgent(
            llm=llm, sub_agents={}, memory=None, config=sample_config["agent"]
        ),
    ]
    for agent in agents:
        offenders = [name for name in agent.tools if _forbidden(name)]
        assert offenders == [], f"{agent.name} exposes forbidden tools: {offenders}"


@pytest.mark.unit
def test_retired_execution_agent_has_no_tools(mock_llm, sample_config):
    agent = ExecutionAgent(mock_llm(), create_default_registry(), sample_config)
    assert agent.tools == {}


@pytest.mark.unit
def test_source_tree_imports_no_brokerage_libraries():
    offenders: list[str] = []
    for path in _production_py_files():
        text = path.read_text(encoding="utf-8")
        for match in _BROKERAGE_IMPORT.finditer(text):
            offenders.append(f"{path.relative_to(PACKAGE_ROOT)}: imports {match.group(1)}")
    assert offenders == [], f"brokerage SDK imports found: {offenders}"


@pytest.mark.unit
def test_source_tree_defines_no_order_execution_functions():
    offenders: list[str] = []
    for path in _production_py_files():
        text = path.read_text(encoding="utf-8")
        for match in _EXECUTION_DEF.finditer(text):
            offenders.append(f"{path.relative_to(PACKAGE_ROOT)}: defines {match.group(0)}")
    assert offenders == [], f"order-execution functions found: {offenders}"
