# Architecture

## Overview

This is an **alerts-only, human-in-the-loop stock research assistant** that runs
entirely on Apple Silicon using local MLX LLMs. LLM agents gather market data,
analyze signals, and *propose* evidence-backed research candidates. They cannot
place, stage, size, or log a trade, and they cannot deliver an alert on their own.

Every candidate must pass a **deterministic control plane** (schema validation +
fail-closed policy gates) and a durable **state machine** before it can be shown to
the human operator, who records the only review decision. See
[HUMAN_OVERSIGHT.md](HUMAN_OVERSIGHT.md) for the full safety specification.

## System Diagram

```
                       ┌──────────────────────────┐
                       │      LLM AGENT LAYER       │  (proposes only)
                       │                            │
                       │        Orchestrator        │
                       │     ┌──────┬────────┐       │
                       │     ▼      ▼        ▼       │
                       │ Research Analysis  Risk     │
                       │ (data)  (signals) (commentary)
                       └────────────┬───────────────┘
                                    │ single-line JSON:
                                    │ {candidate, evidence}
                                    ▼
        ┌───────────────────────────────────────────────────┐
        │           DETERMINISTIC CONTROL PLANE               │  (no LLM)
        │                                                     │
        │  CandidateService ── validates (Pydantic) ──▶       │
        │  PolicyService ── fail-closed gates ──▶             │
        │  AlertStore ── state machine + audit + evidence     │
        └───────────────────────────┬─────────────────────────┘
                                     │ pending_review
                    ┌────────────────┼─────────────────┐
                    ▼                                   ▼
          NotificationService                  ReviewService (human)
          (deliver only)                       approved / rejected /
                                               deferred / false_positive
```

## Two Planes

### 1. LLM Agent Layer (proposes)

Agents reason with a shared Phi-3.5-mini model using a ReAct loop. They may only
call typed, read-only data tools. Their sole output of record is a single-line JSON
object `{"candidate": {...}, "evidence": [...]}` — nothing an agent emits is trusted
until the control plane validates it.

### 2. Deterministic Control Plane (decides)

Plain Python + SQLite, entirely outside the LLM loop. It validates agent output,
applies policy gates, enforces the alert state machine, records an append-only
audit trail, and is the only path that can reach `pending_review` or deliver a
notification. It **fails closed**: any missing gate, malformed output, stale data,
or persistence error results in no alert.

## ReAct Loop

Every agent inherits from `BaseAgent` (`agents/base.py`) and runs the same cycle:

```
┌─────────┐     ┌──────────┐     ┌─────────┐
│  Think  │────▶│   Act    │────▶│ Observe │──▶ (repeat, up to max_iterations)
│  (LLM)  │     │  (tool)  │     │ (result)│
└─────────┘     └──────────┘     └─────────┘
                                       │
                                       ▼
                                 Final Answer
```

Each iteration the LLM emits either `Action: tool_name({...})` or `Final Answer: ...`.
Tool calls and arguments are validated with Pydantic (`ToolInvocation`, per-tool
argument models) before execution; malformed actions are rejected, not guessed.

## Agents

| Agent | File | max_iter | Tools |
|-------|------|----------|-------|
| Orchestrator | `agents/orchestrator.py` | 10 | `delegate_research`, `delegate_analysis`, `delegate_risk_check`, `recall_memory`, `check_calendar` |
| Research | `agents/research.py` | 6 | `fetch_prices`, `fetch_news`, `fetch_rss`, `check_earnings`, `get_market_summary` |
| Analysis | `agents/analysis.py` | 8 | `compute_technicals`, `score_sentiment`, `detect_pattern`, `compare_sector`, `compute_correlation` |
| Risk | `agents/risk.py` | 1 | none — produces **non-authoritative** risk commentary only |
| Execution | `agents/execution.py` | 1 | none — **retired** compatibility stub; proves the agent layer has no delivery/trade capability |

The Orchestrator owns the shared LLM and passes it to sub-agents. The Risk agent is
a commentary role: the deterministic `PolicyService`, not the LLM, owns all
eligibility decisions. There is intentionally **no** execution/notification tool
exposed to any agent.

## Alert Lifecycle (State Machine)

Enforced in `services/alert_store.py` by allowed-transition maps and DB constraints:

```
draft ─▶ evidence_ready ─▶ risk_checked ─▶ pending_review
pending_review ─▶ approved | rejected | deferred | expired
approved | rejected | deferred | expired ─▶ evaluated
```

- Only `ReviewService` (holding an internal token) can write the human states
  `approved` / `rejected` / `deferred`. A direct `transition()` into those raises
  `PermissionError`.
- `pending_review` requires stored evidence **and** passing policy records, applied
  atomically in one transaction (`create_pending_review`).
- `NotificationService` accepts only an existing `pending_review` alert ID; it
  cannot construct content or change state.

## Policy Gates

`services/policy_service.py` evaluates each candidate fail-closed. All gates must
pass:

| Gate | Rule |
|------|------|
| `data_quality` | evidence present and `candidate.data_quality >= policy.min_data_quality` |
| `freshness` | every evidence snapshot within `max_evidence_age_seconds` |
| `cooldown` | no non-draft alert for the symbol within `risk.cooldown_minutes` |
| `daily_budget` | alerts created in last 24h `< risk.max_daily_alerts` |
| `duplicate` | candidate+evidence fingerprint not already stored |
| `event` | (optional) material-event block when `policy.block_material_events` |
| `volatility` | (optional) high-volatility block when `policy.block_high_volatility` |

## Contracts (`models/alerts.py`)

Versioned Pydantic models with `extra="forbid"`:

- `AlertCandidate` — symbol (regex), signal (`bullish|bearish|neutral`), confidence
  and data_quality (0–1), created_at/expires_at, model_id/model_parameters,
  prompt_version, policy_version.
- `EvidenceSnapshot` — source, retrieved_at, cache_age_seconds, content, and an
  auto-computed SHA-256 `content_hash` (immutable provenance).
- `PolicyResult` / `PolicyDecision` — per-gate outcome and overall `passed`.
- `AlertStatus` — the state-machine enum.

## Data & Tools

### Market/technical tools (`tools/`)

- `market_data.py`: `fetch_prices`, `fetch_news`, `get_market_summary`,
  `check_earnings` — yfinance-backed with a 300s in-process TTL cache. Every
  function degrades gracefully (returns an `error` field) when yfinance is missing
  or a call fails.
- `technical.py`: `compute_technicals` (RSI, MACD histogram, Bollinger %, ADX, EMA
  cross + composite score), `detect_pattern`, `compare_sector`, `compute_correlation`.
  Uses `pandas-ta` when available with a pure-pandas fallback.
- `sentiment.py`: `score_sentiment` — FinBERT (`ProsusAI/finbert`) on MPS with CPU
  fallback, lazily loaded.
- `notifications.py`: `NotificationService` / `send_notification` — delivery
  boundary only; requires a persisted `pending_review` alert.

Tools are registered centrally in `tools/registry.py` (`create_default_registry`).
Agents reference tools by name; the base loop resolves them at call time. `fetch_rss`
is currently a registered stub returning `[]`.

## Memory

| Component | File | Used by default pipeline? |
|-----------|------|---------------------------|
| Episodic (SQLite: trades, outcomes, reflections, strategy adjustments) | `memory/episodic.py` | ✅ orchestrator `recall_memory` + performance summary |
| Working (in-cycle key/value context) | `memory/working.py` | ✅ orchestrator |
| Semantic (FAISS / brute-force vector search) | `memory/semantic.py` | ⚪ available and tested, **not wired** into `create_system` |

## Models

| Model | Framework | Loaded at runtime | RAM |
|-------|-----------|-------------------|-----|
| Phi-3.5-mini-instruct-4bit (shared by all agents) | MLX | ✅ always (lazy on first inference) | ~2.5 GB |
| ProsusAI/finbert (sentiment) | PyTorch (MPS) | ✅ lazy, on first sentiment call | ~0.5 GB |
| BAAI/bge-small-en-v1.5 (semantic memory) | sentence-transformers | ⚪ optional (semantic memory not wired) | ~0.1 GB |
| Meta-Llama-3.1-8B-Instruct-4bit (heavy reasoning) | MLX | ⚪ config only, **not loaded** | ~5.5 GB |

`MLXLLM.generate()` builds a sampler via `make_sampler` on mlx-lm ≥0.20 and falls
back to the legacy `temp` kwarg on older versions.

## Memory Footprint

**Actual peak ≈ 5–6 GB.** `main.py` applies a hard MLX cap at startup from
`runtime.mlx_memory_budget_gb` (default 50 GB) via `MLX_METAL_MEMORY_BUDGET` and,
when available, `mx.set_memory_limit` — before any model loads. This keeps the
system far below the 96 GB Mac Studio ceiling.

## Runtime Flow (`main.py`)

```
load_config()
    │
    ▼
apply_memory_budget()          # cap MLX memory before any import of mlx models
    │
    ▼
create_system()                # shared LLM, registry, EpisodicMemory,
    │                          # AlertStore/PolicyService/CandidateService,
    │                          # NotificationService, sub-agents, Orchestrator
    ▼
while True:
    if is_market_open():       # US/Eastern, weekday, config-driven
        orchestrator.run_cycle(watchlist)
            → agents propose {candidate, evidence}
            → CandidateService.create_from_agent_output()  # validate + policy
            → (if approved) AlertStore → pending_review
            → NotificationService.send(alert_id)
    sleep(poll_interval_seconds)
```

Human review happens out of band via the CLI (`review/cli.py` → `ReviewService`).

## Configuration (`config.yaml`)

| Section | Controls |
|---------|----------|
| `watchlist` | symbols with name/sector |
| `models` | orchestrator (Phi-3.5), reasoning (Llama, optional), sentiment (FinBERT), embeddings (bge-small) |
| `agent` | `max_iterations`, reflection/adaptation toggles, planning horizon |
| `data` | poll interval, history window, news lookback, cache TTL |
| `decision` | initial signal weights and score thresholds |
| `risk` | cooldown, max daily alerts, max drawdown/position (advisory), volatility multiplier |
| `policy` | version, min data quality, max evidence age, event/volatility block toggles |
| `alerts` | macOS notifications, optional Telegram |
| `market_hours` | timezone, open/close, `active_only` |
| `memory` | episodic DB path, record cap, similarity threshold |
| `runtime` | `mlx_memory_budget_gb` hard cap |

## Testing

69 tests under `tests/` (`test_agents`, `test_tools`, `test_memory`,
`test_integration`, `test_e2e`, `test_services`). `MockLLM` (in `tests/conftest.py`)
returns scripted responses so the full suite runs without downloading any model.
Pytest markers (`unit`, `integration`, `e2e`, `slow`, `requires_mlx`) are defined;
most tests are unmarked and run via the default `./scripts/run_tests.sh all`.

## Key Design Decisions

1. **Alerts-only, human-in-the-loop:** the product never trades. Agents propose;
   humans decide. No brokerage, order, or order-staging code path exists.
2. **Two planes:** creative reasoning (LLM) is separated from authority
   (deterministic control plane). Only the latter can create/deliver an alert.
3. **Fail closed:** malformed output, stale data, tool failure, or DB error yields
   no alert, never a best-effort one.
4. **Typed everything:** tool calls and agent output are Pydantic-validated;
   untrusted news/tool text can never redefine policy or invoke tools.
5. **Immutable provenance:** every fact carries source, timestamp, cache age, and a
   content hash; every transition/decision/delivery/review is an append-only audit event.
6. **Local-only inference:** all models run on Apple Silicon via MLX/MPS — no cloud
   APIs, no data egress.
7. **Shared LLM instance:** one Phi-3.5-mini serves all agents to minimize memory.
8. **15-minute data lag acknowledged:** yfinance quotes are delayed; the system
   produces research alerts, not time-sensitive trade signals.
