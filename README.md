# MLX Human-Reviewed Stock Alerts

An Apple Silicon / MLX research prototype that uses specialist agents to research
and prioritize stock-market signals for **human review**. It is alerts-only:
it never connects to a brokerage, stages orders, or executes trades.

**Target platform:** Mac Studio (M2 Ultra / 96GB unified RAM)

## Safety Status

This is a **personal-research prototype**. The deterministic control plane is
implemented and tested: schema-validated candidates, fail-closed policy gates, a
durable alert state machine, an append-only audit trail, human-only review states,
and a delivery boundary with no execution capability (see `services/` and
`tests/test_services/`). No code path can reach a brokerage or place, stage, or log
an order. Review the acceptance criteria in [HUMAN_OVERSIGHT.md](HUMAN_OVERSIGHT.md)
before relying on it.

## Features

- 🤖 **Two-plane design** — LLM agents *propose*; a deterministic control plane *decides*
- 🧠 **ReAct reasoning** — Think → Act → Observe loops over typed, read-only data tools
- 📊 **Technical analysis** — RSI, MACD, Bollinger, ADX, EMA cross via pandas-ta (pure-pandas fallback)
- 📰 **Sentiment analysis** — Financial news scoring via FinBERT (MPS-accelerated)
- 🛡️ **Fail-closed policy gates** — data quality, freshness, cooldown, daily budget,
  duplicate, and optional event/volatility checks, all outside the LLM
- 🔒 **Enforced lifecycle** — `draft → evidence_ready → risk_checked → pending_review
  → approved|rejected|deferred|expired → evaluated`, enforced in code + DB constraints
- 🧑 **Human-only review** — approve / reject / defer / false-positive via a local CLI
- 💾 **Auditable memory** — immutable evidence snapshots, review history, append-only audit events
- 🔔 **macOS review alerts** — evidence-backed notifications labeled "research alert only"

## Quick Start

### 1. Setup

```bash
# Clone the repo
git clone https://github.com/vhdesai/mlx-stock-alerts.git
cd mlx-stock-alerts

# Create environment and install dependencies
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Download Models

```bash
chmod +x scripts/download_models.sh
./scripts/download_models.sh
```

Downloads the required models (~2.8 GB) to `~/.cache/huggingface/hub/`. The
optional Llama-3.1-8B model (~4.7 GB, gated Meta repo) is skipped unless you set
`DOWNLOAD_LLAMA=1`.

### 3. Run Tests

```bash
chmod +x scripts/run_tests.sh

./scripts/run_tests.sh              # All 69 tests (recommended)
./scripts/run_tests.sh unit         # Only tests tagged @pytest.mark.unit
./scripts/run_tests.sh integration  # Only tests tagged @pytest.mark.integration
./scripts/run_tests.sh e2e          # Only tests tagged @pytest.mark.e2e
./scripts/run_tests.sh coverage     # Full run with coverage report
```

Tests use a `MockLLM`, so the full suite runs without downloading any model. Markers
are defined but applied to only a subset of tests; run the default `all` for full
coverage.

### 4. Run the System

```bash
# Run (waits for market hours by default)
python main.py

# Force run outside market hours (for testing)
# Edit config.yaml: set market_hours.active_only: false
python main.py
```

The MLX memory budget is capped automatically from `config.yaml`
(`runtime.mlx_memory_budget_gb`, default 50 GB) before any model loads — no manual
env var needed. To override, set `MLX_METAL_MEMORY_BUDGET` in your shell.

### 5. Review Alerts (human-in-the-loop)

Delivered alerts sit in `pending_review`. Record your decision with the local CLI —
this is the **only** way to write a human review state:

```bash
python -m review.cli <alert_id> approved  --reviewer you --note "worth watching"
python -m review.cli <alert_id> rejected  --reviewer you --note "weak signal"
python -m review.cli <alert_id> deferred  --reviewer you --deadline 1760000000
python -m review.cli <alert_id> false_positive --reviewer you
```

## Configuration

Edit `config.yaml` to customize:

```yaml
watchlist:
  - {symbol: AAPL, name: Apple, sector: tech}
  # ...

models:
  orchestrator: {name: "mlx-community/Phi-3.5-mini-instruct-4bit"}
  reasoning:    {name: "mlx-community/Meta-Llama-3.1-8B-Instruct-4bit"}  # optional, not loaded by default
  sentiment:    {name: "ProsusAI/finbert", device: "mps"}
  embeddings:   {name: "BAAI/bge-small-en-v1.5"}

runtime:
  mlx_memory_budget_gb: 50   # hard cap on MLX unified memory
```

Do not add brokerage credentials or order-routing configuration. The product
boundary is alerts-only.

## Memory Budget

Actual runtime footprint: **~5–6 GB** (well under the 50 GB target on a 96 GB Mac Studio).
The system enforces a hard cap via `runtime.mlx_memory_budget_gb` in `config.yaml` (default 50 GB).

| Model | Framework | Loaded at runtime | RAM |
|-------|-----------|-------------------|-----|
| Phi-3.5-mini-instruct-4bit (shared by all agents) | MLX | ✅ always | ~2.5 GB |
| ProsusAI/finbert (sentiment) | PyTorch (MPS) | ✅ lazy, on first sentiment call | ~0.5 GB |
| Python + torch + pandas + faiss runtime | — | ✅ | ~2–3 GB |
| BAAI/bge-small-en-v1.5 (semantic memory) | sentence-transformers | ⚪ optional (not wired by default) | ~0.1 GB |
| Meta-Llama-3.1-8B-Instruct-4bit (heavy reasoning) | MLX | ⚪ optional (config only, not loaded) | ~5.5 GB |

> All agents share a **single** Phi-3.5-mini instance. Llama-3.1-8B is defined in
> `config.yaml` for future heavy-reasoning use but is **not loaded** by the default
> pipeline. Even enabling every optional model stays under ~12 GB.

## Project Structure

```
├── agents/           # LLM ReAct agents that PROPOSE research candidates
│   ├── orchestrator.py   # coordinates the cycle, assembles candidates
│   ├── research.py       # market data + news gathering
│   ├── analysis.py       # technicals + sentiment scoring
│   ├── risk.py           # non-authoritative risk commentary
│   └── execution.py      # retired stub — no delivery/trade capability
├── services/         # Deterministic control plane that DECIDES (no LLM)
│   ├── candidate_service.py  # validate agent output + run policy
│   ├── policy_service.py     # fail-closed eligibility gates
│   ├── alert_store.py        # SQLite state machine + audit + evidence
│   └── review_service.py     # the only writer of human review states
├── review/           # Local human-review CLI (review/cli.py)
├── models/           # alerts.py (Pydantic contracts), mlx_llm.py, mlx_embeddings.py, alerts delivery
├── tools/            # Typed, read-only data tools + notification boundary + registry
├── memory/           # Episodic (SQLite), working (in-cycle), semantic (optional)
├── tests/            # 69 tests: agents, tools, memory, integration, e2e, services, safety
├── scripts/          # run_tests.sh, download_models.sh, memory_monitor.py
├── data/             # Runtime SQLite DB (git-ignored)
├── config.yaml       # Watchlist, models, policy, risk, market hours, runtime cap
├── main.py           # Entry point: budget cap → build system → market-hours loop
└── requirements.txt  # Python dependencies
```

## Tech Stack

- **Python 3.11+** — Runtime
- **MLX / mlx-lm** — Apple Silicon LLM inference (shared Phi-3.5-mini)
- **PyTorch + MPS** — FinBERT sentiment analysis (Metal-accelerated)
- **Pydantic** — Versioned contracts and tool/output validation
- **SQLAlchemy + SQLite** — Alert store (state machine + audit) and episodic memory
- **pandas-ta** — Technical indicators (pure-pandas fallback)
- **yfinance** — Market data (15-min delayed)
- **FAISS** — Semantic similarity search (optional; not wired into the default pipeline)
- **pytest** — Automated testing framework

## Documentation

- [HUMAN_OVERSIGHT.md](HUMAN_OVERSIGHT.md) — Required review lifecycle, safety
  controls, audit model, and implementation acceptance criteria
- [ARCHITECTURE.md](ARCHITECTURE.md) — System design, data flow, and agent interactions
- [AGENTS.md](AGENTS.md) — Agent orchestration guide and operational instructions
- [CHANGELOG.md](CHANGELOG.md) — Version history and notable changes
- [CONTRIBUTING.md](CONTRIBUTING.md) — How to contribute
- [SECURITY.md](SECURITY.md) — Security policy and vulnerability reporting

## License

[MIT](LICENSE.md) — See [LICENSE.md](LICENSE.md) for details.
