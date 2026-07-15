"""The sole application service permitted to record human review outcomes."""
from __future__ import annotations

from models.alerts import AlertStatus
from services.alert_store import AlertStore, ReviewRecord, _REVIEW_TOKEN


class ReviewService:
    def __init__(self, store: AlertStore):
        self.store = store

    def record(self, alert_id: str, action: str, reviewer: str, note: str = "",
               review_deadline: float | None = None) -> None:
        if action == "false_positive":
            action = AlertStatus.REJECTED.value
        target = AlertStatus(action)
        if target not in {AlertStatus.APPROVED, AlertStatus.REJECTED, AlertStatus.DEFERRED}:
            raise ValueError("review action must be approved, rejected, deferred, or false_positive")
        if target == AlertStatus.DEFERRED and review_deadline is None:
            raise ValueError("deferred review requires a deadline")
        with self.store._session() as session:
            record = self.store._require(session, alert_id)
            self.store._transition_in_session(session, record, target)
            record.review_action = action
            record.reviewer_note = note
            session.add(ReviewRecord(alert_id=alert_id, action=action, reviewer=reviewer,
                                     note=note, review_deadline=review_deadline))
            self.store._append(session, alert_id, "human_review", {"action": action, "reviewer": reviewer})
