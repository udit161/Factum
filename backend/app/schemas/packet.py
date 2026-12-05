from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel


class RepresentmentPacketManifest(BaseModel):
    packet_id: str
    generated_at: str
    dispute_id: str
    order_id: str
    merchant_recommendation: str
    contradiction_score: int
    risk_level: str
    dispute_summary: Dict[str, Any]
    timeline: List[Dict[str, Any]]
    proof_flags: List[Dict[str, Any]]
    supporting_evidence: Dict[str, Any]
    rebuttal_narrative: str
    rebuttal_source: str
