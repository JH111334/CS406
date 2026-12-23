"""Chi muc thuc the offline, RRF va bo phieu entity cho pipeline truy xuat."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

try:
    from ..preprocessing.entity_canonicalizer import ascii_fold, normalize_nfc
except (ImportError, ValueError):
    from preprocessing.entity_canonicalizer import ascii_fold, normalize_nfc


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Doc tep JSONL UTF-8."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[str]],
    k: int = 60,
    top_n: int | None = None,
) -> list[tuple[str, float]]:
    """Gop nhieu danh sach xep hang bang RRF voi hang so k=60."""
    if k < 1:
        raise ValueError("RRF k must be positive")
    scores: dict[str, float] = defaultdict(float)
    for ranking in ranked_lists:
        seen: set[str] = set()
        for rank_idx, item_id in enumerate(ranking, start=1):
            if item_id in seen:
                continue
            seen.add(item_id)
            scores[item_id] += 1.0 / (k + rank_idx)
    ordered = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
    return ordered[:top_n] if top_n is not None else ordered


@dataclass(frozen=True, slots=True)
class EntitySearchHit:
    """Ket qua truy xuat kem entity_id va bang thong tin tong quat."""

    item_id: str
    asset_id: str
    score: float
    rank: int
    primary_entity_id: str | None
    primary_entity_name: str
    q1_answer: str
    q2_answer: str
    category: str


class EntityCatalogIndex:
    """Nap va kiem chung toan ven bo 5 bang JSONL thuc the truoc buoc embedding."""

    def __init__(
        self,
        entities: dict[str, dict[str, Any]],
        gallery_items: dict[str, dict[str, Any]],
        general_info: dict[str, dict[str, Any]],
        links_by_entity: dict[str, list[str]],
    ) -> None:
        self.entities = entities
        self.gallery_items = gallery_items
        self.general_info = general_info
        self.links_by_entity = links_by_entity
        self._alias_lookup: dict[str, list[str]] = defaultdict(list)
        self._accented_lookup: dict[str, list[str]] = defaultdict(list)
        for eid, row in entities.items():
            names = [row["canonical_name"], *(row.get("aliases") or [])]
            seen_keys: set[str] = set()
            seen_accented: set[str] = set()
            for name in names:
                exact_k = normalize_nfc(name).casefold()
                if exact_k and exact_k not in seen_accented:
                    seen_accented.add(exact_k)
                    self._accented_lookup[exact_k].append(eid)
                for key in (exact_k, ascii_fold(name)):
                    if key and key not in seen_keys:
                        seen_keys.add(key)
                        self._alias_lookup[key].append(eid)

    @classmethod
    def from_directory(cls, catalog_dir: Path, *, verify_hashes: bool = True) -> "EntityCatalogIndex":
        """Nap catalog tu thu muc da READY va kiem tra SHA-256 cung khoa ngoai."""
        root = catalog_dir.resolve()
        if not (root / "READY").is_file():
            raise ValueError(f"ENTITY_CATALOG_NOT_READY: {root}")
        manifest = json.loads((root / "MANIFEST.json").read_text(encoding="utf-8"))
        required_files = (
            "entities.jsonl",
            "gallery_items.jsonl",
            "item_entity_links.jsonl",
            "general_info_table.jsonl",
        )
        for filename in required_files:
            info = manifest["files"].get(filename)
            if info is None:
                raise ValueError(f"MISSING_MANIFEST_ENTRY: {filename}")
            target = root / filename
            if not target.is_file():
                raise ValueError(f"MISSING_CATALOG_FILE: {filename}")
            if verify_hashes:
                raw = target.read_bytes()
                if len(raw) != info["bytes"] or hashlib.sha256(raw).hexdigest() != info["sha256"]:
                    raise ValueError(f"CATALOG_HASH_MISMATCH: {filename}")

        entities = {row["entity_id"]: row for row in _read_jsonl(root / "entities.jsonl")}
        gallery_items = {row["item_id"]: row for row in _read_jsonl(root / "gallery_items.jsonl")}
        general_info = {row["item_id"]: row for row in _read_jsonl(root / "general_info_table.jsonl")}
        links_by_entity: dict[str, list[str]] = defaultdict(list)
        seen_pairs: set[tuple[str, str]] = set()
        for link in _read_jsonl(root / "item_entity_links.jsonl"):
            eid = link["entity_id"]
            iid = link["item_id"]
            if eid not in entities:
                raise ValueError(f"DANGLING_ENTITY_ID: {eid}")
            if iid not in gallery_items:
                raise ValueError(f"DANGLING_ITEM_ID: {iid}")
            if (eid, iid) not in seen_pairs:
                seen_pairs.add((eid, iid))
                links_by_entity[eid].append(iid)

        return cls(
            entities=entities,
            gallery_items=gallery_items,
            general_info=general_info,
            links_by_entity=dict(links_by_entity),
        )

    def lookup_entities(self, query: str) -> list[dict[str, Any]]:
        """Tim thuc the theo ID, ten chuan hoa, alias hoac cum tu co dau trong cau truy van."""
        cleaned = normalize_nfc(query)
        if not cleaned:
            return []
        if cleaned in self.entities:
            return [self.entities[cleaned]]
        exact_ids = self._alias_lookup.get(cleaned.casefold(), [])
        if exact_ids:
            return [self.entities[eid] for eid in exact_ids]
        words = [w.strip(".,:;!?\"'()[]{}") for w in cleaned.casefold().split()]
        words = [w for w in words if w]
        if len(words) <= 4:
            fold_ids = self._alias_lookup.get(ascii_fold(cleaned), [])
            if fold_ids:
                return [self.entities[eid] for eid in fold_ids]
        if len(words) >= 2:
            return self._match_phrases(words)
        return []

    def _match_phrases(self, words: list[str]) -> list[dict[str, Any]]:
        """Ưu tiên cụm dài có dấu và giữ thứ tự khớp đầu tiên."""
        matched_ids: list[str] = []
        seen_eids: set[str] = set()
        max_len = min(len(words), 5)
        for length in range(max_len, 1, -1):
            for start in range(len(words) - length + 1):
                ngram = " ".join(words[start : start + length])
                for eid in self._accented_lookup.get(ngram, ()):
                    if eid not in seen_eids:
                        seen_eids.add(eid)
                        matched_ids.append(eid)
        if matched_ids:
            return [self.entities[eid] for eid in matched_ids[:3]]
        return []

    def search_by_entity(self, query: str, *, top_k: int = 10) -> list[EntitySearchHit]:
        """Truy xuat danh sach anh gan voi thuc the kem bang thong tin chung."""
        if top_k < 1:
            raise ValueError("top_k must be positive")
        matched = self.lookup_entities(query)
        if not matched:
            return []
        candidate_scores: Counter[str] = Counter()
        for rank_weight, ent in enumerate(matched):
            weight = 1.0 / (1 + rank_weight)
            for item_id in self.links_by_entity.get(ent["entity_id"], []):
                item = self.gallery_items.get(item_id)
                if not item or not item.get("is_searchable"):
                    continue
                boost = 1.5 if item.get("primary_entity_id") == ent["entity_id"] else 1.0
                candidate_scores[item_id] += weight * boost

        ordered = sorted(candidate_scores.items(), key=lambda pair: (-pair[1], pair[0]))[:top_k]
        return self._format_hits(ordered)

    def rerank_by_entity_voting(
        self,
        visual_hits: Sequence[tuple[str, float]],
        *,
        top_k: int = 10,
        vote_weight: float = 0.25,
    ) -> list[EntitySearchHit]:
        """Dung bo phieu entity_id tu Top ung vien thi giac de day anh dung chu the len dau."""
        if top_k < 1:
            raise ValueError("top_k must be positive")
        if not visual_hits:
            return []
        entity_votes: Counter[str] = Counter()
        for rank_idx, (item_id, _) in enumerate(visual_hits, start=1):
            item = self.gallery_items.get(item_id)
            if not item:
                continue
            decay = 1.0 / (rank_idx + 1)
            for eid in item.get("entity_ids") or []:
                weight = 1.5 if eid == item.get("primary_entity_id") else 0.5
                entity_votes[eid] += decay * weight

        max_vote = max(entity_votes.values()) if entity_votes else 1.0
        reranked: list[tuple[str, float]] = []
        for item_id, base_score in visual_hits:
            item = self.gallery_items.get(item_id)
            if not item:
                continue
            eid = item.get("primary_entity_id")
            bonus = (entity_votes.get(eid, 0.0) / max_vote) if eid else 0.0
            reranked.append((item_id, float(base_score) + vote_weight * bonus))

        reranked.sort(key=lambda pair: (-pair[1], pair[0]))
        return self._format_hits(reranked[:top_k])

    def _format_hits(self, scored_items: Sequence[tuple[str, float]]) -> list[EntitySearchHit]:
        """Dinh dang ket qua kem bang thong tin 2 cau hoi VQA."""
        hits: list[EntitySearchHit] = []
        for idx, (item_id, score) in enumerate(scored_items, start=1):
            item = self.gallery_items[item_id]
            info = self.general_info.get(item_id, {})
            hits.append(
                EntitySearchHit(
                    item_id=item_id,
                    asset_id=item["asset_id"],
                    score=round(float(score), 6),
                    rank=idx,
                    primary_entity_id=item.get("primary_entity_id"),
                    primary_entity_name=str(item.get("primary_entity_name") or ""),
                    q1_answer=str(info.get("q1_answer") or ""),
                    q2_answer=str(info.get("q2_answer") or ""),
                    category=str(item.get("category") or ""),
                )
            )
        return hits
