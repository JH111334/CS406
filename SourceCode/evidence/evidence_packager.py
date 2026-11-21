"""Đóng gói ảnh Top-K, điểm tương đồng và thực thể văn hóa."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


def package_retrieval_evidence(
    query_id: str,
    query_text: Optional[str],
    retrieved_items: list[dict[str, Any]],
    top_k: int = 5,
) -> dict[str, Any]:
    """Dong goi ket qua truy xuat thanh Evidence Packet JSON chuan."""
    evidence_items = []
    collected_entities = set()

    for item in retrieved_items[:top_k]:
        meta = item.get("metadata", {})
        ents = meta.get("entities", [])
        for e in ents:
            if e:
                collected_entities.add(e)

        evidence_items.append({
            "rank": item.get("rank", 1),
            "item_id": item.get("item_id", ""),
            "similarity_score": item.get("similarity_score", 0.0),
            "distance": item.get("distance", 0.0),
            "category": meta.get("category", ""),
            "image_path": meta.get("image_path", ""),
            # Giữ trường tương thích khi SQLite có nhãn QA ngoài phạm vi retrieval.
            "vqa_context": {},
            "cultural_entities": ents,
        })

    packet = {
        "schema_version": "1.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "query": {
            "query_id": query_id,
            "query_text": query_text or "",
            "retrieval_mode": "visual_histogram_baseline",
        },
        "retrieved_evidence": evidence_items,
        "summary": {
            "total_candidates": len(evidence_items),
            "unique_entities_found": sorted(list(collected_entities)),
            "top_confidence": evidence_items[0]["similarity_score"] if evidence_items else 0.0,
        },
    }
    return packet


def save_evidence_packet(
    packet: dict[str, Any],
    output_path: Path,
) -> Path:
    """Ghi goi bang chung ra tep JSON."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(packet, f, ensure_ascii=False, indent=2)
    return output_path
