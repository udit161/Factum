"""Chargeback analytics, ROI summary, and contradiction-rule calibration routes."""

from __future__ import annotations

from collections import defaultdict
from datetime import timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models import DisputeCase, MerchantUser, RuleCalibrationLog
from app.db.session import get_db
from app.security.auth import get_current_merchant

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/summary")
def get_analytics_summary(
    db: Session = Depends(get_db),
    current_user: MerchantUser = Depends(get_current_merchant),
) -> Dict[str, Any]:
    """Return recovered revenue, win rate by reason code, turnaround time, and rule calibration stats."""
    disputes = (
        db.query(DisputeCase)
        .filter(DisputeCase.merchant_id == current_user.merchant_id)
        .all()
    )

    total_disputes = len(disputes)
    total_claimed = round(sum(d.claimed_amount for d in disputes), 2)

    won_disputes = [d for d in disputes if (d.outcome_status or "").upper() == "WON"]
    lost_disputes = [d for d in disputes if (d.outcome_status or "").upper() == "LOST"]
    expired_disputes = [d for d in disputes if (d.outcome_status or "").upper() == "EXPIRED"]
    submitted_disputes = [d for d in disputes if d.submitted_at is not None and not d.outcome_status]

    total_recovered_revenue = round(sum(d.claimed_amount for d in won_disputes), 2)
    decided_count = len(won_disputes) + len(lost_disputes)
    overall_win_rate = round((len(won_disputes) / decided_count) * 100.0, 1) if decided_count > 0 else 0.0

    turnaround_seconds: List[float] = []
    reason_buckets: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"reason_code": "", "total": 0, "won": 0, "lost": 0, "expired": 0, "recovered_amount": 0.0}
    )

    for d in disputes:
        bucket = reason_buckets[d.reason_code]
        bucket["reason_code"] = d.reason_code
        bucket["total"] += 1
        outcome = (d.outcome_status or "").upper()
        if outcome == "WON":
            bucket["won"] += 1
            bucket["recovered_amount"] = round(bucket["recovered_amount"] + d.claimed_amount, 2)
        elif outcome == "LOST":
            bucket["lost"] += 1
        elif outcome == "EXPIRED":
            bucket["expired"] += 1

        if d.disputed_at and d.updated_at:
            start = d.disputed_at.replace(tzinfo=timezone.utc) if d.disputed_at.tzinfo is None else d.disputed_at
            end = d.updated_at.replace(tzinfo=timezone.utc) if d.updated_at.tzinfo is None else d.updated_at
            delta = (end - start).total_seconds()
            if delta >= 0:
                turnaround_seconds.append(delta)

    win_rate_by_reason_code: List[Dict[str, Any]] = []
    for code, stats in sorted(reason_buckets.items()):
        decided = stats["won"] + stats["lost"]
        stats["win_rate"] = round((stats["won"] / decided) * 100.0, 1) if decided > 0 else 0.0
        win_rate_by_reason_code.append(stats)

    avg_turnaround = round(sum(turnaround_seconds) / len(turnaround_seconds), 2) if turnaround_seconds else 0.0

    # Rule calibration stats from RuleCalibrationLog
    cal_logs = (
        db.query(RuleCalibrationLog)
        .filter(RuleCalibrationLog.merchant_id == current_user.merchant_id)
        .all()
    )
    rule_buckets: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"rule_id": "", "total_fired": 0, "won_count": 0, "lost_count": 0, "weights": []}
    )
    for log in cal_logs:
        if not log.contradicts_claim:
            continue
        rb = rule_buckets[log.rule_id]
        rb["rule_id"] = log.rule_id
        rb["total_fired"] += 1
        rb["weights"].append(log.rule_weight)
        if log.outcome == "WON":
            rb["won_count"] += 1
        elif log.outcome == "LOST":
            rb["lost_count"] += 1

    rule_calibration: List[Dict[str, Any]] = []
    for _, rb in sorted(rule_buckets.items()):
        decided = rb["won_count"] + rb["lost_count"]
        win_rate = round((rb["won_count"] / decided) * 100.0, 1) if decided > 0 else 0.0
        avg_weight = round(sum(rb["weights"]) / len(rb["weights"]), 1) if rb["weights"] else 0.0
        delta = 5 if win_rate >= 70.0 and decided > 0 else (-5 if win_rate < 40.0 and decided > 0 else 0)
        rule_calibration.append(
            {
                "rule_id": rb["rule_id"],
                "total_fired": rb["total_fired"],
                "won_count": rb["won_count"],
                "lost_count": rb["lost_count"],
                "win_rate": win_rate,
                "avg_weight": avg_weight,
                "suggested_weight_delta": delta,
            }
        )

    return {
        "merchant_id": current_user.merchant_id,
        "total_disputes": total_disputes,
        "total_claimed_amount": total_claimed,
        "total_recovered_revenue": total_recovered_revenue,
        "overall_win_rate": overall_win_rate,
        "avg_arbitration_turnaround_seconds": avg_turnaround,
        "outcomes": {
            "won": len(won_disputes),
            "lost": len(lost_disputes),
            "expired": len(expired_disputes),
            "submitted": len(submitted_disputes),
            "open": total_disputes - len(won_disputes) - len(lost_disputes) - len(expired_disputes) - len(submitted_disputes),
        },
        "win_rate_by_reason_code": win_rate_by_reason_code,
        "rule_calibration": rule_calibration,
    }
