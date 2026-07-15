# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- **mlx-lm version compatibility** — `MLXLLM.generate()` now builds a sampler via
  `make_sampler` on mlx-lm ≥0.20 and falls back to the legacy `temp` kwarg on older
  versions, so inference runs across mlx-lm releases on Apple Silicon.
- `MLXLLM.unload()` prefers `mx.clear_cache()` with a fallback to the deprecated
  `mx.metal.clear_cache()`.

### Added

- **Brokerage-prohibition safety test** (`tests/test_safety/test_no_brokerage.py`) —
  asserts HUMAN_OVERSIGHT.md acceptance criterion #1: the production registry and live
  agents expose no order/brokerage/delivery tools, and the source tree imports no
  brokerage SDKs and defines no order-execution functions.
- **Enforced MLX memory cap** — `runtime.mlx_memory_budget_gb` (default 50 GB) is
  applied at startup (env var + runtime limit) before any model loads. Actual
  runtime footprint is ~5–6 GB (Phi-3.5-mini + FinBERT + Python).
- `download_models.sh` makes the ~4.7 GB Llama-3.1-8B download optional
  (`DOWNLOAD_LLAMA=1`); the default required download is ~2.8 GB.

### Changed

- Documentation memory tables corrected to reflect the true runtime footprint:
  Llama-3.1-8B and semantic-memory embeddings are optional and not loaded by the
  default pipeline; embeddings use sentence-transformers (`BAAI/bge-small-en-v1.5`).

### Planned

- Alerts-only human oversight: explicit review actions, deterministic alert-policy
  gates, immutable evidence/audit records, and offline-only learning promotion.
- GitHub Actions CI workflow for automated testing
- Backtesting script (`scripts/backtest.py`) for historical signal validation
- Real-time data source integration (polygon.io or alpaca)
- Portfolio dashboard web UI

## [0.1.0] — 2026-07-14

### Added

- **Two-plane, alerts-only architecture** — an LLM agent layer that *proposes*
  research candidates and a deterministic control plane that *decides* eligibility
  and owns all state. No agent can trade, stage an order, or mark a review action.
- **Specialist agents (shared Phi-3.5-mini)** — Orchestrator (delegation + memory),
  Research (read-only market/news tools), Analysis (technicals + sentiment), and Risk
  (non-authoritative commentary). Execution is a retired, tool-less stub.
- **ReAct reasoning loops** — bounded Think → Act → Observe cycles with per-agent
  `max_iterations` and typed, allow-listed, read-only tools.
- **Agent output contract** — a single-line JSON `{candidate, evidence}` validated
  against Pydantic contracts (`extra="forbid"`) before anything is persisted.
- **Deterministic control plane** — `CandidateService` (validate + gate),
  `PolicyService` (fail-closed gates: data quality, freshness, cooldown, daily budget,
  duplicate, optional event/volatility), and versioned `PolicyDecision` records.
- **Alert state machine + audit** — `AlertStore` (SQLite) enforces
  draft → evidence_ready → risk_checked → pending_review → {approved|rejected|deferred|
  expired} → evaluated, with immutable SHA-256 evidence snapshots and an append-only
  audit trail.
- **Human review** — `ReviewService` is the only writer of human review states;
  `review/cli.py` records `approved`/`rejected`/`deferred`/`false_positive`.
- **Notifications** — `NotificationService` delivers only persisted `pending_review`
  alerts (macOS `osascript`; console/mock elsewhere) and states no order was placed.
- **MLX LLM integration** — Phi-3.5-mini-instruct-4bit shared across all agents
  (~2.5 GB); version-robust `generate()` across mlx-lm releases.
- **FinBERT sentiment analysis** — financial news scoring via PyTorch MPS (lazy load).
- **Technical analysis** — RSI, MACD, Bollinger Bands, and volume/pattern tools.
- **Memory** — episodic (SQLite, used by orchestrator), working (per-cycle KV, used),
  and semantic (FAISS/brute-force, implemented and tested, not wired into the default
  pipeline).
- **Enforced MLX memory cap** — `runtime.mlx_memory_budget_gb` applied before any
  model loads.
- **Market-hours scheduler** and **memory monitoring** (`scripts/memory_monitor.py`).

### Testing

- **69 automated tests** using a `MockLLM` framework (no model download required),
  covering agents, tools, memory, control-plane services, integration, e2e flow, and
  a safety suite that asserts no brokerage/order-execution path exists.
- **Pytest configuration** — `unit`/`integration`/`e2e` markers (applied to a subset;
  the default run executes the full suite) with coverage support.

### Infrastructure

- Target platform: Mac Studio (Apple Silicon, 96 GB unified RAM; ≤50 GB target).
- Actual runtime footprint: ~5–6 GB (Phi-3.5-mini + FinBERT + Python).
- Default model download ~2.8 GB; optional Llama-3.1-8B (~4.7 GB) via `DOWNLOAD_LLAMA=1`.
- Python 3.11+ required for MLX framework support.
- Configuration via `config.yaml` (watchlist, models, decision, risk, policy, alerts,
  market hours, memory, runtime).
