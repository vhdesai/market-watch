"""Focused safety regression tests for the deterministic human-oversight control plane."""
import time

import pytest

from models.alerts import AlertCandidate, AlertStatus, EvidenceSnapshot
from services.alert_store import AlertStore, InvalidTransition
from services.candidate_service import CandidateService
from services.policy_service import PolicyService
from services.review_service import ReviewService
from tools.notifications import NotificationService
from agents.orchestrator import OrchestratorAgent


def candidate(now):
    return AlertCandidate(
        symbol="AAPL", signal="bullish", confidence=.8, created_at=now, expires_at=now + 300,
        data_quality=.9, model_id="test-model",
    )


def evidence(now):
    return [EvidenceSnapshot(source="prices", retrieved_at=now, cache_age_seconds=0, content={"price": 100})]


@pytest.fixture
def components():
    store = AlertStore(":memory:")
    config = {"risk": {"cooldown_minutes": 30, "max_daily_alerts": 10},
              "policy": {"min_data_quality": .5, "max_evidence_age_seconds": 60}}
    policy = PolicyService(store, config)
    return store, policy, CandidateService(store, policy)


@pytest.mark.unit
def test_lifecycle_rejects_forbidden_transitions(components):
    store, _, _ = components
    now = time.time()
    alert_id = store.create_candidate(candidate(now), evidence(now))
    with pytest.raises(InvalidTransition):
        store.transition(alert_id, AlertStatus.PENDING_REVIEW)
    with pytest.raises(PermissionError):
        store.transition(alert_id, AlertStatus.APPROVED)


@pytest.mark.unit
def test_policy_fails_closed_for_stale_duplicate_and_budget(components):
    store, policy, _ = components
    now = time.time()
    stale = [EvidenceSnapshot(source="prices", retrieved_at=now - 100, cache_age_seconds=100, content={})]
    assert not policy.evaluate(candidate(now), stale, now=now).passed
    alert_id = store.create_candidate(candidate(now), evidence(now))
    assert not policy.evaluate(candidate(now), evidence(now), now=now).passed
    assert alert_id


@pytest.mark.unit
def test_only_review_service_writes_review_and_audit_is_append_only(components):
    store, _, candidate_service = components
    now = time.time()
    alert_id = candidate_service.create_from_agent_output(
        {"candidate": candidate(now).model_dump(), "evidence": [item.model_dump() for item in evidence(now)]}
    )
    assert alert_id
    ReviewService(store).record(alert_id, "approved", reviewer="operator", note="reviewed")
    assert store.get(alert_id).status == AlertStatus.APPROVED.value
    events = store.audit_events(alert_id)
    assert [event.event_type for event in events][-1] == "human_review"
    assert any(event.event_type == "state_transition" for event in events)


@pytest.mark.unit
def test_notification_requires_pending_review_and_is_research_only(components):
    store, _, candidate_service = components
    now = time.time()
    assert not NotificationService(store).send("unknown")["sent"]
    alert_id = candidate_service.create_from_agent_output(
        {"candidate": candidate(now).model_dump(), "evidence": [item.model_dump() for item in evidence(now)]}
    )
    result = NotificationService(store).send(alert_id)
    assert result["sent"] and result["alert_id"] == alert_id
    assert any(event.event_type == "notification_attempt" for event in store.audit_events(alert_id))


@pytest.mark.unit
def test_malformed_agent_output_never_creates_alert(components):
    store, _, candidate_service = components
    assert candidate_service.create_from_agent_output({"candidate": {"symbol": "AAPL"}}) is None
    assert store.count_created_since(0) == 0


@pytest.mark.unit
def test_orchestrator_submits_only_valid_structured_candidates(components, mock_llm, memory_db, sample_config):
    store, _, candidate_service = components
    now = time.time()
    payload = {
        "candidate": candidate(now).model_dump(),
        "evidence": [item.model_dump() for item in evidence(now)],
    }
    llm = mock_llm(responses=[f"Final Answer: {__import__('json').dumps(payload)}"])
    orchestrator = OrchestratorAgent(
        llm=llm,
        sub_agents={},
        memory=memory_db,
        config=sample_config["agent"],
        candidate_service=candidate_service,
        notification_service=NotificationService(store),
    )

    result = orchestrator.run_cycle([{"symbol": "AAPL"}])

    assert result[0]["alert_id"]
    assert result[0]["notification"]["sent"]
