"""Minimal local human review CLI; agents never invoke this module."""
from __future__ import annotations

import argparse

from services.alert_store import AlertStore
from services.review_service import ReviewService


def main() -> None:
    parser = argparse.ArgumentParser(description="Record a human research-alert review")
    parser.add_argument("alert_id")
    parser.add_argument("action", choices=("approved", "rejected", "deferred", "false_positive"))
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--note", default="")
    parser.add_argument("--deadline", type=float)
    parser.add_argument("--db", default="data/stock_alerts.db")
    args = parser.parse_args()
    ReviewService(AlertStore(args.db)).record(
        args.alert_id, args.action, args.reviewer, args.note, args.deadline
    )


if __name__ == "__main__":
    main()
