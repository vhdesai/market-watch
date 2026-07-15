"""SQLite persistence and lifecycle enforcement for research alerts."""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from contextlib import contextmanager
from typing import Any

from sqlalchemy import CheckConstraint, Column, Float, ForeignKey, Integer, String, Text, create_engine, event
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from models.alerts import AlertCandidate, AlertStatus, EvidenceSnapshot

Base = declarative_base()
_REVIEW_TOKEN = object()

_TRANSITIONS = {
    AlertStatus.DRAFT: {AlertStatus.EVIDENCE_READY},
    AlertStatus.EVIDENCE_READY: {AlertStatus.RISK_CHECKED},
    AlertStatus.RISK_CHECKED: {AlertStatus.PENDING_REVIEW},
    AlertStatus.PENDING_REVIEW: {
        AlertStatus.APPROVED, AlertStatus.REJECTED, AlertStatus.DEFERRED, AlertStatus.EXPIRED,
    },
    AlertStatus.APPROVED: {AlertStatus.EVALUATED},
    AlertStatus.REJECTED: {AlertStatus.EVALUATED},
    AlertStatus.DEFERRED: {AlertStatus.EVALUATED},
    AlertStatus.EXPIRED: {AlertStatus.EVALUATED},
    AlertStatus.EVALUATED: set(),
}
_HUMAN_STATES = {AlertStatus.APPROVED, AlertStatus.REJECTED, AlertStatus.DEFERRED}


class AlertRecord(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','evidence_ready','risk_checked','pending_review','approved','rejected','deferred','expired','evaluated')",
            name="valid_alert_status",
        ),
    )
    alert_id = Column(String, primary_key=True)
    policy_version = Column(String, nullable=False)
    prompt_version = Column(String, nullable=False)
    model_id = Column(String, nullable=False)
    model_parameters = Column(Text, nullable=False)
    symbol = Column(String, nullable=False, index=True)
    signal = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    created_at = Column(Float, nullable=False, index=True)
    expires_at = Column(Float, nullable=False)
    status = Column(String, nullable=False, index=True)
    evidence_hash = Column(String, nullable=False)
    fingerprint = Column(String, nullable=False, unique=True, index=True)
    data_quality = Column(Float, nullable=False)
    risk_checks = Column(Text, nullable=False, default="[]")
    review_action = Column(String)
    reviewer_note = Column(Text)
    evidence = relationship("EvidenceRecord", back_populates="alert", cascade="all, delete-orphan")


class EvidenceRecord(Base):
    __tablename__ = "evidence_snapshots"
    id = Column(Integer, primary_key=True, autoincrement=True)
    alert_id = Column(String, ForeignKey("alerts.alert_id"), nullable=False, index=True)
    source = Column(String, nullable=False)
    retrieved_at = Column(Float, nullable=False)
    cache_age_seconds = Column(Float, nullable=False)
    content = Column(Text, nullable=False)
    content_hash = Column(String, nullable=False)
    alert = relationship("AlertRecord", back_populates="evidence")


class AuditEvent(Base):
    __tablename__ = "alert_audit_events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    alert_id = Column(String, ForeignKey("alerts.alert_id"), nullable=False, index=True)
    event_type = Column(String, nullable=False)
    created_at = Column(Float, nullable=False, default=time.time)
    payload = Column(Text, nullable=False)


class ReviewRecord(Base):
    __tablename__ = "alert_reviews"
    id = Column(Integer, primary_key=True, autoincrement=True)
    alert_id = Column(String, ForeignKey("alerts.alert_id"), nullable=False, unique=True)
    action = Column(String, nullable=False)
    reviewer = Column(String, nullable=False)
    note = Column(Text)
    review_deadline = Column(Float)
    created_at = Column(Float, nullable=False, default=time.time)


class InvalidTransition(ValueError):
    pass


class AlertStore:
    def __init__(self, db_path: str = "data/stock_alerts.db"):
        url = "sqlite:///:memory:" if db_path == ":memory:" else f"sqlite:///{db_path}"
        self.engine = create_engine(url, future=True)
        if url.startswith("sqlite"):
            event.listen(self.engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)

    @contextmanager
    def _session(self):
        session = self.Session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @staticmethod
    def fingerprint(candidate: AlertCandidate, evidence_hash: str) -> str:
        text = f"{candidate.symbol}|{candidate.signal}|{evidence_hash}"
        return hashlib.sha256(text.encode()).hexdigest()

    def create_candidate(self, candidate: AlertCandidate, evidence: list[EvidenceSnapshot]) -> str:
        with self._session() as session:
            return self._create_candidate_in_session(session, candidate, evidence)

    def _create_candidate_in_session(self, session, candidate: AlertCandidate,
                                     evidence: list[EvidenceSnapshot]) -> str:
        if not evidence:
            raise ValueError("candidate requires evidence")
        evidence_hash = hashlib.sha256(
            "".join(sorted(item.content_hash for item in evidence)).encode()
        ).hexdigest()
        alert_id = str(uuid.uuid4())
        record = AlertRecord(
            alert_id=alert_id, policy_version=candidate.policy_version, prompt_version=candidate.prompt_version,
            model_id=candidate.model_id, model_parameters=json.dumps(candidate.model_parameters, sort_keys=True),
            symbol=candidate.symbol, signal=candidate.signal, confidence=candidate.confidence,
            created_at=candidate.created_at, expires_at=candidate.expires_at, status=AlertStatus.DRAFT.value,
            evidence_hash=evidence_hash, fingerprint=self.fingerprint(candidate, evidence_hash),
            data_quality=candidate.data_quality, risk_checks="[]",
        )
        session.add(record)
        for item in evidence:
            session.add(EvidenceRecord(
                alert_id=alert_id, source=item.source, retrieved_at=item.retrieved_at,
                cache_age_seconds=item.cache_age_seconds,
                content=json.dumps(item.content, sort_keys=True, default=str),
                content_hash=item.content_hash,
            ))
        self._append(session, alert_id, "candidate_created", {"status": AlertStatus.DRAFT.value})
        return alert_id

    def _append(self, session, alert_id: str, event_type: str, payload: dict[str, Any]) -> None:
        session.add(AuditEvent(alert_id=alert_id, event_type=event_type, payload=json.dumps(payload, sort_keys=True)))

    def append_audit(self, alert_id: str, event_type: str, payload: dict[str, Any]) -> None:
        with self._session() as session:
            self._require(session, alert_id)
            self._append(session, alert_id, event_type, payload)

    def _require(self, session, alert_id: str) -> AlertRecord:
        record = session.get(AlertRecord, alert_id)
        if record is None:
            raise KeyError(f"unknown alert {alert_id}")
        return record

    def transition(self, alert_id: str, target: AlertStatus, *, risk_checks: list[dict] | None = None,
                   _token: object | None = None) -> None:
        if target in _HUMAN_STATES and _token is not _REVIEW_TOKEN:
            raise PermissionError("human review service is required for review outcomes")
        with self._session() as session:
            record = self._require(session, alert_id)
            self._transition_in_session(session, record, target, risk_checks)

    def _transition_in_session(self, session, record: AlertRecord, target: AlertStatus,
                               risk_checks: list[dict] | None = None) -> None:
        current = AlertStatus(record.status)
        if target not in _TRANSITIONS[current]:
            raise InvalidTransition(f"{current.value} cannot transition to {target.value}")
        if target == AlertStatus.PENDING_REVIEW:
            checks = risk_checks or json.loads(record.risk_checks)
            if not record.evidence or not checks or not all(item.get("passed") for item in checks):
                raise InvalidTransition("pending_review requires evidence and passing policy records")
        if risk_checks is not None:
            record.risk_checks = json.dumps(risk_checks, sort_keys=True)
        record.status = target.value
        self._append(session, record.alert_id, "state_transition", {"from": current.value, "to": target.value})

    def create_pending_review(self, candidate: AlertCandidate, evidence: list[EvidenceSnapshot],
                              risk_checks: list[dict]) -> str:
        """Persist a complete approved control-plane transaction atomically."""
        with self._session() as session:
            alert_id = self._create_candidate_in_session(session, candidate, evidence)
            record = self._require(session, alert_id)
            self._append(session, alert_id, "policy_decision", {"passed": True, "results": risk_checks})
            self._transition_in_session(session, record, AlertStatus.EVIDENCE_READY)
            self._transition_in_session(session, record, AlertStatus.RISK_CHECKED, risk_checks)
            self._transition_in_session(session, record, AlertStatus.PENDING_REVIEW)
            return alert_id

    def get(self, alert_id: str) -> AlertRecord | None:
        with self._session() as session:
            return self._require(session, alert_id)

    def get_pending_review(self, alert_id: str) -> AlertRecord:
        record = self.get(alert_id)
        if record.status != AlertStatus.PENDING_REVIEW.value:
            raise InvalidTransition("notification requires a pending_review alert")
        return record

    def count_created_since(self, since: float) -> int:
        with self._session() as session:
            return session.query(AlertRecord).filter(AlertRecord.created_at >= since).count()

    def has_recent_symbol(self, symbol: str, since: float) -> bool:
        with self._session() as session:
            return session.query(AlertRecord).filter(
                AlertRecord.symbol == symbol, AlertRecord.created_at >= since,
                AlertRecord.status != AlertStatus.DRAFT.value,
            ).count() > 0

    def has_fingerprint(self, fingerprint: str) -> bool:
        with self._session() as session:
            return session.query(AlertRecord).filter_by(fingerprint=fingerprint).count() > 0

    def audit_events(self, alert_id: str) -> list[AuditEvent]:
        with self._session() as session:
            return session.query(AuditEvent).filter_by(alert_id=alert_id).order_by(AuditEvent.id).all()

    def expire_due(self, now: float | None = None) -> int:
        """Expire only pending-review records that passed their review window."""
        now = time.time() if now is None else now
        with self._session() as session:
            records = session.query(AlertRecord).filter(
                AlertRecord.status == AlertStatus.PENDING_REVIEW.value,
                AlertRecord.expires_at <= now,
            ).all()
            for record in records:
                self._transition_in_session(session, record, AlertStatus.EXPIRED)
            return len(records)
