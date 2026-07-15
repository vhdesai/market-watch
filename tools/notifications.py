"""Delivery boundary for persisted research alerts; it has no execution capability."""
from __future__ import annotations

import json
import logging
import platform
import subprocess

from services.alert_store import AlertStore

logger = logging.getLogger(__name__)


def _apple_string(value: str) -> str:
    """Return an AppleScript string literal without allowing script interpolation."""
    return json.dumps(value, ensure_ascii=False)


class NotificationService:
    def __init__(self, store: AlertStore):
        self.store = store

    def send(self, alert_id: str, urgency: str = "medium") -> dict:
        try:
            alert = self.store.get_pending_review(alert_id)
        except (KeyError, ValueError) as exc:
            return {"sent": False, "error": str(exc)}
        title = f"Research alert: {alert.symbol}"
        message = (
            f"{alert.signal} signal ({alert.confidence:.0%}). "
            "Research alert only. No order has been placed."
        )
        if platform.system() != "Darwin":
            logger.info("[MOCK NOTIFICATION] %s: %s", title, message)
            result = {"sent": True, "channel": "mock", "alert_id": alert_id}
        else:
            sound = "Hero" if urgency == "high" else "default"
            script = (
                f"display notification {_apple_string(message)} "
                f"with title {_apple_string(title)} sound name {_apple_string(sound)}"
            )
            try:
                completed = subprocess.run(["osascript", "-e", script], capture_output=True, timeout=5)
                result = {"sent": completed.returncode == 0, "channel": "macos", "alert_id": alert_id}
                if completed.returncode:
                    result["error"] = completed.stderr.decode(errors="replace")
            except Exception as exc:
                result = {"sent": False, "error": str(exc), "alert_id": alert_id}
        self.store.append_audit(alert_id, "notification_attempt", result)
        return result


def send_notification(alert_id: str, *, store: AlertStore | None = None, urgency: str = "medium", **_: object) -> dict:
    """Deliver only a persisted pending-review alert; arbitrary message text is rejected."""
    if store is None:
        return {"sent": False, "error": "a configured alert store is required"}
    return NotificationService(store).send(alert_id, urgency)
