"""Notification tests use only persisted pending-review records."""
import time
import pytest
from models.alerts import AlertCandidate, EvidenceSnapshot
from services.alert_store import AlertStore
from services.candidate_service import CandidateService
from services.policy_service import PolicyService
from tools.notifications import NotificationService, send_notification


@pytest.mark.unit
def test_notification_rejects_arbitrary_content():
    assert not send_notification("not-an-alert")["sent"]


@pytest.mark.unit
def test_notification_accepts_pending_review_alert_only():
    now = time.time()
    store = AlertStore(":memory:")
    service = CandidateService(store, PolicyService(store, {"risk": {}, "policy": {"max_evidence_age_seconds": 60}}))
    alert_id = service.create_from_agent_output({"candidate": AlertCandidate(
        symbol="AAPL", signal="bullish", confidence=.8, created_at=now, expires_at=now + 600,
        data_quality=.8, model_id="test",
    ).model_dump(), "evidence": [EvidenceSnapshot(
        source="prices", retrieved_at=now, cache_age_seconds=0, content={"price": 1},
    ).model_dump()]})
    assert NotificationService(store).send(alert_id)["sent"]
