"""Validated candidate assembly that connects agents to the deterministic control plane."""
from __future__ import annotations

import logging
from typing import Any

from pydantic import ValidationError

from models.alerts import AlertCandidate, AlertStatus, EvidenceSnapshot
from services.alert_store import AlertStore
from services.policy_service import PolicyService

logger = logging.getLogger(__name__)


class CandidateService:
    def __init__(self, store: AlertStore, policy: PolicyService):
        self.store = store
        self.policy = policy

    def create_from_agent_output(self, output: dict[str, Any], *, indicators: dict[str, Any] | None = None) -> str | None:
        """Return a pending-review ID only for a complete, policy-approved payload."""
        try:
            candidate = AlertCandidate.model_validate(output["candidate"])
            evidence = [EvidenceSnapshot.model_validate(item) for item in output["evidence"]]
        except (KeyError, TypeError, ValidationError):
            return None
        candidate = candidate.model_copy(update={"policy_version": self.policy.version})
        decision = self.policy.evaluate(candidate, evidence, indicators)
        if not decision.passed:
            return None
        try:
            checks = [result.model_dump() for result in decision.results]
            return self.store.create_pending_review(candidate, evidence, checks)
        except Exception:
            # A persistence or state-machine failure must not emit an alert.
            logger.exception("failed to persist policy-approved research candidate")
            return None
