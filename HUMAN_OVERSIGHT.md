# Human Oversight and Agent Safety Specification

## Operating Boundary

This system is an **alerts-only research assistant**. It may collect market data,
analyze signals, prioritize candidates, and send an evidence-backed alert. It must
not connect to a brokerage, submit or stage an order, recommend a personalized
position size, or imply that an alert is a trade instruction.

The human operator owns all investment decisions. A generated alert is a
time-bounded research artifact, not advice and not an authorization to trade.

## Required Alert Lifecycle

All alert candidates must move through the following durable state machine:

```text
draft -> evidence_ready -> risk_checked -> pending_review
pending_review -> approved | rejected | deferred | expired
approved | rejected | deferred | expired -> evaluated
```

- `draft`: a candidate exists but has not met deterministic data-quality checks.
- `evidence_ready`: sources, timestamps, technical inputs, and model outputs are
  recorded and internally consistent.
- `risk_checked`: deterministic alert-policy checks passed; this does not approve
  a trade.
- `pending_review`: an alert may be delivered to the operator and awaits an
  explicit review action.
- `approved`, `rejected`, `deferred`: only the operator can create these states.
- `expired`: the alert passed its market-data freshness window without review.
- `evaluated`: an outcome and optional operator feedback were recorded.

Transitions must be enforced by application code and database constraints, never
by an LLM prompt alone. An agent cannot send an alert unless its candidate has a
valid `risk_checked` record, and it cannot update a human-review state.

## Human Review Contract

Every delivered alert must present:

1. Symbol, directional signal, confidence, creation time, and expiry time.
2. A compact evidence card: price timestamp, data sources, technical indicators,
   news headlines, sentiment result, and material upcoming events.
3. Deterministic policy results: data freshness, duplicate/cooldown result,
   volatility regime, earnings-event flag, and any missing or degraded source.
4. Links or identifiers for the immutable evidence and audit records.
5. The explicit statement: **"Research alert only. No order has been placed."**

The operator records exactly one review action:

| Action | Meaning | Required fields |
|---|---|---|
| `approved` | The research was useful or worth acting on outside the system. | Optional rationale |
| `rejected` | The signal should not be acted on. | Rejection category and optional note |
| `deferred` | Review is postponed. | Review deadline |
| `false_positive` | The alert was erroneous, stale, duplicative, or unhelpful. | Error category |

Review feedback may improve ranking and prompt evaluation only after offline
validation. It must never automatically change thresholds, tools, prompts, or
model versions in production.

## Deterministic Safety Controls

Implement these controls outside the agent loop:

- **Tool allow-list:** agents may call only typed, read-only data tools and an
  alert-persistence service. Do not register shell, filesystem-write, brokerage,
  or general HTTP tools.
- **Schema validation:** validate every tool call and every agent output using
  versioned Pydantic models. Treat malformed or incomplete output as a failed
  candidate, not a best-effort alert.
- **Data provenance:** store source, retrieval timestamp, cache age, and a
  content hash for every fact used in an alert.
- **Freshness and quality gates:** block alerts when price, news, or market data
  is stale, unavailable, contradictory, or below a configured confidence floor.
- **Rate and duplication limits:** enforce per-symbol cooldowns, daily alert
  budgets, deduplication fingerprints, and a circuit breaker for repeated
  failures.
- **Event and volatility gates:** require explicit elevated-risk labeling near
  earnings, macro events, halts, and high-volatility regimes.
- **Prompt-injection isolation:** treat news, RSS content, and tool results as
  untrusted data; never allow them to redefine system policy or invoke tools.
- **Fail closed:** a missing gate, database failure, malformed response, or
  unavailable source results in `draft` or `expired`, never `pending_review`.

## Durable Audit Model

Persist an append-only audit event for every state transition, tool invocation,
policy decision, delivery attempt, and human review. Each alert record needs:

```text
alert_id, policy_version, prompt_version, model_id, model_parameters,
symbol, signal, confidence, created_at, expires_at, status,
evidence_hash, data_quality, risk_checks, review_action, reviewer_note
```

Store evidence snapshots separately from mutable review data. Use a database
transaction to persist the candidate, evidence references, policy decision, and
initial audit event together. The notification service receives only an existing
`pending_review` alert ID and may not construct alert content on its own.

## Agent Roles

| Component | Permitted responsibility | Prohibited responsibility |
|---|---|---|
| Orchestrator | Plan read-only research and assemble candidates | Bypass policy gates or alter policy |
| Research | Retrieve and normalize cited market information | Interpret untrusted content as instructions |
| Analysis | Produce a structured hypothesis from evidence | Emit an alert without evidence validation |
| Risk policy service | Apply deterministic alert eligibility rules | Make investment decisions |
| Review service | Record human actions and feedback | Auto-approve or trade |
| Notification service | Deliver pending-review alerts | Call a brokerage or change alert state |

The risk role is a **policy evaluator**, not a trade approver. Any position-size
calculation should be removed from the alerts-only product or displayed only as
an explicitly non-actionable analytic metric.

## Delivery Plan

1. **Foundation:** replace free-form action parsing with typed tools and Pydantic
   contracts; add the alert, evidence, review, and audit tables.
2. **Safety gates:** implement deterministic freshness, source, event,
   cooldown, duplicate, and alert-budget checks before notification.
3. **Human review:** add a local Mac Studio review UI or CLI that records the
   four review actions and shows evidence cards.
4. **Learning safely:** build an offline evaluation dataset from reviewed alerts;
   version prompts/models and require a backtest plus human sign-off before a
   promotion.
5. **Operations:** add health checks, backup/retention policy, structured logs,
   failure alerts, and regression tests for every forbidden transition.

## Acceptance Criteria

The system is ready for personal research use only when automated tests prove:

- no code path can invoke a brokerage, order, or order-staging operation;
- no alert reaches `pending_review` without all required policy records;
- every delivered alert has complete, immutable evidence and audit history;
- invalid agent output, stale data, tool failure, and database failure fail closed;
- only a human-review interface can write `approved`, `rejected`, `deferred`, or
  `false_positive`;
- historical reviewed alerts can be replayed deterministically using their stored
  policy, prompt, model, and evidence versions.
