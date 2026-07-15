# Agent Orchestration Guide

This repository targets an **alerts-only, human-reviewed multi-agent system**.
Specialists run bounded ReAct loops on local MLX models, but deterministic services
control alert eligibility and state. No agent may trade, stage an order, alter
policy, or mark a human review action.

## Non-Negotiable Operating Rules

1. Agents use read-only, typed, allow-listed tools only.
2. Agent output is a candidate, never an actionable trade or a final alert.
3. Application code validates evidence, freshness, policy rules, and state before
   an alert can become `pending_review`.
4. Notifications state that no order has been placed and link to the evidence card.
5. A human records `approved`, `rejected`, `deferred`, or `false_positive`; agents
   may read aggregated feedback only in offline, versioned evaluation.
6. Tool, schema, model, prompt, data, and policy failures fail closed.

The authoritative lifecycle and acceptance criteria are in
[HUMAN_OVERSIGHT.md](HUMAN_OVERSIGHT.md).

## One-time Setup

Run once to create a virtual environment, install dependencies, and download models:

```bash
# macOS (Apple Silicon required)
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Download models (~2.8 GB required; set DOWNLOAD_LLAMA=1 for the optional 4.7 GB Llama)
chmod +x scripts/download_models.sh
./scripts/download_models.sh

# Verify the LLM loads and generates (note: generate() takes a messages list)
python -c "from models.mlx_llm import MLXLLM; m = MLXLLM('mlx-community/Phi-3.5-mini-instruct-4bit'); print(m.generate([{'role':'user','content':'Say hi'}]))"
```

## Running the System

```bash
# Production mode (respects market hours)
python main.py

# Force run outside market hours (for testing)
# Edit config.yaml: market_hours.active_only: false
python main.py

# Monitor memory usage while running
python scripts/memory_monitor.py

# Record a human review decision on a delivered (pending_review) alert
python -m review.cli <alert_id> approved --reviewer you --note "worth watching"
```

## Agent Cycle

The orchestrator runs a continuous loop during market hours:

```
Every poll_interval_seconds (default 60s), while the market is open:
    1. Orchestrator reviews the watchlist and delegates research
    2. Research returns price + news + market context (evidence)
    3. Orchestrator delegates analysis (technicals + sentiment)
    4. Orchestrator optionally delegates risk commentary
    5. Orchestrator emits a single-line JSON {candidate, evidence}
    6. CandidateService validates the payload (Pydantic contracts)
    7. PolicyService applies fail-closed eligibility gates
    8. On full pass, AlertStore persists evidence + decision atomically → pending_review
    9. NotificationService delivers the pending-review alert
    10. A human records an explicit review action via review/cli.py
```

## Agent Descriptions

### Orchestrator Agent (`agents/orchestrator.py`, max_iterations 10)

The top-level coordinator. Decides what to investigate and delegates to specialists.
If a candidate is warranted, its Final Answer is a single-line JSON
`{"candidate": {...}, "evidence": [...]}` that the deterministic `CandidateService`
validates and gates — the agent never persists or delivers anything itself.

**Tools:** `delegate_research`, `delegate_analysis`, `delegate_risk_check`,
`recall_memory`, `check_calendar`. It may not call a notification service, alter
policy, or self-adjust strategy.

### Research Agent (`agents/research.py`, max_iterations 6)

Gathers raw market data and news for a given ticker.

**Tools (typed, read-only):** `fetch_prices`, `fetch_news`, `fetch_rss`,
`check_earnings`, `get_market_summary`.

### Analysis Agent (`agents/analysis.py`, max_iterations 8)

Computes technical indicators and sentiment scores, producing a composite signal.

**Tools (typed, read-only):** `compute_technicals`, `score_sentiment`,
`detect_pattern`, `compare_sector`, `compute_correlation`.

### Risk Agent (`agents/risk.py`, max_iterations 1)

Produces **non-authoritative** risk commentary (volatility, event, cooldown context)
only. It has no tools and cannot approve, reject, size, or stage a trade. Eligibility
is owned by the deterministic `PolicyService`, not this agent.

### Execution Agent (`agents/execution.py`) — retired

A compatibility stub with no tools and a prompt that refuses all action. It exists
only to prove the agent layer has no delivery/trade capability (asserted in
`tests/test_agents/test_execution.py`).

## Control Plane (deterministic, no LLM)

### PolicyService (`services/policy_service.py`)

Applies fail-closed gates — data quality, freshness, cooldown, daily budget,
duplicate fingerprint, and optional event/volatility — and returns a versioned
`PolicyDecision`. Never a trade approval.

### CandidateService (`services/candidate_service.py`)

Validates the agent's `{candidate, evidence}` payload against Pydantic contracts,
runs `PolicyService`, and — only on full pass — persists a `pending_review` alert.

### AlertStore (`services/alert_store.py`)

SQLite persistence with an enforced state machine, immutable evidence snapshots, and
an append-only audit trail. Human review states require `ReviewService`'s token.

### ReviewService (`services/review_service.py`) & NotificationService (`tools/notifications.py`)

`ReviewService` is the only writer of `approved`/`rejected`/`deferred`.
`NotificationService` delivers only a persisted `pending_review` alert and appends a
delivery audit event; it cannot construct content or change state.

**Target input:** a persisted alert ID in `pending_review`; it returns a delivery
audit event only.

## Running Tests

```bash
chmod +x scripts/run_tests.sh

./scripts/run_tests.sh              # All 69 tests (recommended)
./scripts/run_tests.sh unit         # Tests tagged @pytest.mark.unit
./scripts/run_tests.sh integration  # Tests tagged @pytest.mark.integration
./scripts/run_tests.sh e2e          # Tests tagged @pytest.mark.e2e
./scripts/run_tests.sh coverage     # Full run with coverage report
```

All tests use `MockLLM` (in `tests/conftest.py`), so no model download is required.
Markers are defined but applied to only a subset; the default `all` runs everything.

## Memory Budget

The MLX memory budget is capped automatically at startup from `config.yaml`
(`runtime.mlx_memory_budget_gb`, default 50 GB) before any model loads. No manual
env var is required. To override, export `MLX_METAL_MEMORY_BUDGET` before running.

Runtime breakdown:

| Component | Loaded by default | RAM Usage |
|-----------|-------------------|-----------|
| Phi-3.5-mini-instruct-4bit (shared by all agents) | ✅ | ~2.5 GB |
| FinBERT (MPS, lazy) | ✅ | ~0.5 GB |
| Python + torch + pandas + faiss + SQLite | ✅ | ~2–3 GB |
| bge-small-en-v1.5 (semantic memory) | ⚪ optional | ~0.1 GB |
| Meta-Llama-3.1-8B-Instruct-4bit (heavy reasoning) | ⚪ optional (not loaded) | ~5.5 GB |
| **Actual peak** | | **~5–6 GB** |

All agents share the single Phi-3.5-mini instance. Llama-3.1-8B is configured for
future use but is not loaded by the default pipeline.

## Configuration Reference

Key `config.yaml` settings (see the file for the full, commented version):

```yaml
watchlist:
  - {symbol: AAPL, name: Apple, sector: tech}
  # ... one entry per ticker (symbol/name/sector)

models:
  orchestrator: {name: "mlx-community/Phi-3.5-mini-instruct-4bit", max_tokens: 512, temperature: 0.1}
  reasoning:    {name: "mlx-community/Meta-Llama-3.1-8B-Instruct-4bit", ...}  # configured, not loaded by default
  sentiment:    {name: "ProsusAI/finbert", device: "mps"}
  embeddings:   {name: "BAAI/bge-small-en-v1.5"}  # semantic memory, not wired into the default pipeline

agent:
  max_iterations: 10
  reflection_enabled: false
  adaptation_enabled: false

data:
  poll_interval_seconds: 60
  history_days: 90
  news_lookback_hours: 24
  cache_ttl_seconds: 300

decision:
  initial_weights: {technical: 0.40, sentiment: 0.30, momentum: 0.20, memory: 0.10}
  thresholds:      {buy_score: 0.65, sell_score: -0.65, confidence_min: 0.55}

risk:
  max_position_pct: 0.05
  cooldown_minutes: 30
  max_daily_alerts: 10
  volatility_multiplier: 1.5

policy:
  version: "v1"
  min_data_quality: 0.55
  max_evidence_age_seconds: 300
  block_material_events: false
  block_high_volatility: false

alerts:
  macos_notifications: true
  telegram: {enabled: false, bot_token: "", chat_id: ""}

market_hours:
  timezone: "US/Eastern"
  open: "09:30"
  close: "16:00"
  active_only: true          # Set false to test outside market hours

memory:
  db_path: "data/stock_alerts.db"
  max_episodic_records: 10000
  similarity_threshold: 0.75

runtime:
  mlx_memory_budget_gb: 50   # Hard cap enforced at startup (real footprint ~5-6 GB)
```

Note: `decision.thresholds` are normalized scores (buy_score/sell_score/confidence_min),
`risk` governs eligibility inputs (cooldown, daily budget, position sizing context), and
`policy` holds the fail-closed gate configuration.

## Troubleshooting

### Models fail to load

```bash
# Verify MLX installation
python -c "import mlx.core as mx; print(mx.default_device())"
# Should print: Device(gpu, 0)

# Re-download a specific model
huggingface-cli download mlx-community/Phi-3.5-mini-instruct-4bit --local-dir-use-symlinks False
```

### Out of memory

- Reduce watchlist size in `config.yaml`
- Keep Llama-3.1-8B disabled (only Phi-3.5-mini is loaded by default)
- Lower `runtime.mlx_memory_budget_gb` in `config.yaml`
- Close other GPU-intensive apps

### Tests fail

```bash
# Ensure dependencies are installed
pip install -r requirements.txt

# Run with verbose output
python -m pytest tests/ -v --tb=long
```

## Notes

- yfinance data is **15-minute delayed** for most tickers — this system produces
  research alerts for human review, never trade signals or orders.
- FinBERT has no MLX port. It runs on PyTorch MPS (still GPU-accelerated on Apple Silicon).
- The system uses macOS native notifications (`osascript`). On other platforms,
  notifications are logged to console instead.
- All agents share a single LLM instance to minimize memory. The orchestrator owns
  the model and passes it to sub-agents during delegation.
