"""Fail-closed deterministic eligibility checks, deliberately outside the LLM loop."""
from __future__ import annotations

import time
from typing import Any

from models.alerts import AlertCandidate, EvidenceSnapshot, PolicyDecision, PolicyResult
from services.alert_store import AlertStore


class PolicyService:
    def __init__(self, store: AlertStore, config: dict[str, Any]):
        self.store = store
        self.config = config
        self.policy = config.get("policy", {})
        self.risk = config.get("risk", {})
        self.data = config.get("data", {})

    @property
    def version(self) -> str:
        return self.policy.get("version", "v1")

    def evaluate(self, candidate: AlertCandidate, evidence: list[EvidenceSnapshot],
                 indicators: dict[str, Any] | None = None, now: float | None = None) -> PolicyDecision:
        now = time.time() if now is None else now
        indicators = indicators or {}
        max_age = self.policy.get("max_evidence_age_seconds", self.data.get("cache_ttl_seconds", 300))
        minimum_quality = self.policy.get("min_data_quality", 0.55)
        cooldown = self.risk.get("cooldown_minutes", 30) * 60
        budget = self.risk.get("max_daily_alerts", 10)
        fingerprint = self.store.fingerprint(
            candidate,
            __import__("hashlib").sha256("".join(sorted(item.content_hash for item in evidence)).encode()).hexdigest(),
        )
        results = [
            PolicyResult(gate="data_quality", passed=bool(evidence) and candidate.data_quality >= minimum_quality,
                         reason="data quality accepted" if candidate.data_quality >= minimum_quality else "data quality below minimum",
                         details={"quality": candidate.data_quality, "minimum": minimum_quality}),
            PolicyResult(gate="freshness", passed=bool(evidence) and all(
                item.cache_age_seconds <= max_age and now - item.retrieved_at <= max_age for item in evidence
            ), reason="evidence is fresh" if evidence and all(item.cache_age_seconds <= max_age and now - item.retrieved_at <= max_age for item in evidence) else "evidence is stale or unavailable",
                         details={"max_age_seconds": max_age}),
            PolicyResult(gate="cooldown", passed=not self.store.has_recent_symbol(candidate.symbol, now - cooldown),
                         reason="cooldown clear" if not self.store.has_recent_symbol(candidate.symbol, now - cooldown) else "symbol cooldown active"),
            PolicyResult(gate="daily_budget", passed=self.store.count_created_since(now - 86400) < budget,
                         reason="daily budget available" if self.store.count_created_since(now - 86400) < budget else "daily alert budget exhausted",
                         details={"limit": budget}),
            PolicyResult(gate="duplicate", passed=not self.store.has_fingerprint(fingerprint),
                         reason="no duplicate fingerprint" if not self.store.has_fingerprint(fingerprint) else "duplicate fingerprint"),
        ]
        event = indicators.get("event")
        volatility = indicators.get("volatility")
        if event is not None:
            blocked = bool(self.policy.get("block_material_events", False) and event.get("material", False))
            results.append(PolicyResult(gate="event", passed=not blocked,
                reason="material event requires explicit labeling" if not blocked else "material event blocked",
                details=dict(event)))
        if volatility is not None:
            blocked = bool(self.policy.get("block_high_volatility", False) and volatility.get("regime") == "high")
            results.append(PolicyResult(gate="volatility", passed=not blocked,
                reason="volatility accepted" if not blocked else "high volatility blocked", details=dict(volatility)))
        return PolicyDecision(policy_version=candidate.policy_version, results=results)
