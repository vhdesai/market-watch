"""Main entry point — runs the agentic stock alert system."""
import logging
import os
import time
import yaml
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def load_config(path: str = "config.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def apply_memory_budget(config: dict) -> None:
    """Cap MLX unified-memory use before any model loads.

    Must run before mlx is imported. Sets the MLX_METAL_MEMORY_BUDGET env var
    (read at import time by mlx) and, when available, the runtime memory limit.
    """
    budget_gb = config.get("runtime", {}).get("mlx_memory_budget_gb", 50)
    budget_bytes = int(budget_gb * 1024 ** 3)
    os.environ.setdefault("MLX_METAL_MEMORY_BUDGET", str(budget_bytes))
    try:
        import mlx.core as mx
        set_limit = getattr(mx, "set_memory_limit", None)
        if set_limit is None and hasattr(mx, "metal"):
            set_limit = getattr(mx.metal, "set_memory_limit", None)
        if set_limit is not None:
            set_limit(budget_bytes)
        logger.info(f"MLX memory budget capped at {budget_gb} GB")
    except Exception as e:
        logger.warning(f"Could not set MLX runtime memory limit ({e}); "
                       "env var MLX_METAL_MEMORY_BUDGET still applies.")


def is_market_open(config: dict) -> bool:
    mh = config.get("market_hours", {})
    if not mh.get("active_only", True):
        return True
    tz = ZoneInfo(mh.get("timezone", "US/Eastern"))
    now = datetime.now(tz)
    if now.weekday() >= 5:
        return False
    market_open = datetime.strptime(mh["open"], "%H:%M").time()
    market_close = datetime.strptime(mh["close"], "%H:%M").time()
    return market_open <= now.time() <= market_close


def create_system(config: dict):
    """Initialize all agents and tools."""
    from models.mlx_llm import MLXLLM
    from tools.registry import create_default_registry
    from agents.orchestrator import OrchestratorAgent
    from agents.research import ResearchAgent
    from agents.analysis import AnalysisAgent
    from agents.risk import RiskAgent
    from memory.episodic import EpisodicMemory
    from services.alert_store import AlertStore
    from services.policy_service import PolicyService
    from services.candidate_service import CandidateService
    from tools.notifications import NotificationService

    # Ensure data directory exists
    Path("data").mkdir(exist_ok=True)

    # Models — all agents share a single LLM instance to save memory
    orchestrator_llm = MLXLLM(
        model_name=config["models"]["orchestrator"]["name"],
        max_tokens=config["models"]["orchestrator"]["max_tokens"],
        temperature=config["models"]["orchestrator"]["temperature"],
    )

    # Tools
    registry = create_default_registry()

    # Memory
    memory = EpisodicMemory(db_path=config["memory"]["db_path"])
    alert_store = AlertStore(db_path=config["memory"]["db_path"])
    policy_service = PolicyService(alert_store, config)
    candidate_service = CandidateService(alert_store, policy_service)
    notification_service = NotificationService(alert_store)

    # Sub-agents (share the same LLM)
    sub_agents = {
        "research": ResearchAgent(orchestrator_llm, registry),
        "analysis": AnalysisAgent(orchestrator_llm, registry),
        "risk": RiskAgent(orchestrator_llm, registry, config),
    }

    # Orchestrator
    orchestrator = OrchestratorAgent(
        llm=orchestrator_llm,
        sub_agents=sub_agents,
        memory=memory,
        config=config.get("agent", {}),
        candidate_service=candidate_service,
        notification_service=notification_service,
    )

    return orchestrator


def main():
    config = load_config()
    apply_memory_budget(config)
    interval = config["data"]["poll_interval_seconds"]

    logger.info("=" * 60)
    logger.info("  AGENTIC STOCK ALERT SYSTEM")
    logger.info(f"  Watchlist: {[s['symbol'] for s in config['watchlist']]}")
    logger.info(f"  Poll interval: {interval}s")
    logger.info(f"  Max iterations per cycle: {config['agent']['max_iterations']}")
    logger.info("=" * 60)

    orchestrator = create_system(config)

    while True:
        if is_market_open(config):
            logger.info("--- Agent cycle starting ---")
            try:
                results = orchestrator.run_cycle(config["watchlist"])
                logger.info(f"--- Cycle complete: {len(results)} results ---")
                for r in results:
                    logger.info(f"  Result: {r.get('cycle_result', 'N/A')}")
            except Exception as e:
                logger.error(f"Cycle failed: {e}", exc_info=True)
        else:
            logger.info("Market closed. Sleeping 60s...")
            time.sleep(60)
            continue

        time.sleep(interval)


if __name__ == "__main__":
    main()
