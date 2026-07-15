"""Versioned, validated contracts for the alerts-only control plane."""
from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AlertStatus(StrEnum):
    DRAFT = "draft"
    EVIDENCE_READY = "evidence_ready"
    RISK_CHECKED = "risk_checked"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    DEFERRED = "deferred"
    EXPIRED = "expired"
    EVALUATED = "evaluated"


class EvidenceSnapshot(BaseModel):
    """An immutable, provenance-bearing copy of a fact used by an alert."""

    model_config = ConfigDict(extra="forbid")
    source: str = Field(min_length=1)
    retrieved_at: float = Field(gt=0)
    cache_age_seconds: float = Field(ge=0)
    content: Any
    content_hash: str | None = None

    @model_validator(mode="after")
    def _hash_content(self):
        if not self.content_hash:
            self.content_hash = hashlib.sha256(
                json.dumps(self.content, sort_keys=True, default=str, separators=(",", ":")).encode()
            ).hexdigest()
        return self


class AlertCandidate(BaseModel):
    """The only accepted structured candidate format from an agent."""

    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(pattern=r"^[A-Z][A-Z0-9.\-]{0,14}$")
    signal: str = Field(pattern=r"^(bullish|bearish|neutral)$")
    confidence: float = Field(ge=0, le=1)
    created_at: float = Field(gt=0)
    expires_at: float = Field(gt=0)
    data_quality: float = Field(ge=0, le=1)
    model_id: str = Field(min_length=1)
    model_parameters: dict[str, Any] = Field(default_factory=dict)
    prompt_version: str = "v1"
    policy_version: str = "v1"

    @field_validator("expires_at")
    @classmethod
    def _expiry_is_after_creation(cls, value: float, info) -> float:
        if value <= info.data.get("created_at", 0):
            raise ValueError("expires_at must be after created_at")
        return value


class PolicyResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gate: str
    passed: bool
    reason: str
    details: dict[str, Any] = Field(default_factory=dict)


class PolicyDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy_version: str
    results: list[PolicyResult]

    @property
    def passed(self) -> bool:
        return all(result.passed for result in self.results)
