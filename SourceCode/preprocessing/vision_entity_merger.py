"""Gộp nhãn thị giác vào danh mục thực thể đã chuẩn hóa."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .catalog_io import CatalogTables, Row, read_jsonl, stable_id
from .entity_canonicalizer import (
    EntityCanonicalizer,
    FOLDER_CANONICAL_OVERRIDES,
    ascii_fold,
    canonicalize_phrase,
    has_vietnamese_diacritics,
    is_noise_or_generic,
    make_entity_id,
    normalize_nfc,
)

_NON_VI_SCRIPT_RE = re.compile(r"[^\u0020-\u007e\u00c0-\u024f\u1e00-\u1eff]")
_TEMPLATE_ECHO_TERMS: tuple[str, ...] = (
    "vật thể phụ",
    "chủ thể chính",
    "thực thể phụ",
    "tối đa",
    "gợi ý từ",
    "nếu rõ",
)
_VISION_FILLER_EXACT: frozenset[str] = frozenset(
    {
        "json",
        "boxer",
        "saucer",
        "bowl",
        "spoon",
        "plate",
        "fork",
        "cup",
        "glass",
        "table",
        "chair",
        "tree",
        "sky",
        "water",
        "road",
        "person",
        "people",
        "man",
        "woman",
        "child",
        "background",
        "tray",
        "candle",
        "kite",
        "vietnam",
        "màu sắc",
        "tay người",
        "tay cầm",
        "người ngồi",
        "trang trí",
        "cây hoa",
        "cây cỏ",
        "cây cối",
        "thị trường",
        "đêm",
        "đường kính",
        "hình nền",
        "chi tiết",
        "khung cảnh",
        "đèn đỏ",
        "đấu sĩ",
        "đảo",
        "tủ giày",
    }
)


def _vocabulary(entities: list[Row]) -> EntityCanonicalizer:
    canonicalizer = EntityCanonicalizer(kb_data={}, folder_consensus={})
    core_by_fold: dict[str, str] = {}
    core_by_lower: dict[str, str] = {}
    for row in entities:
        cname = canonicalize_phrase(row["canonical_name"]) or row["canonical_name"]
        canonicalizer._register_accent_form(cname)
        core_by_lower[cname.casefold()] = cname
        core_by_fold[ascii_fold(cname)] = cname
    for v in FOLDER_CANONICAL_OVERRIDES.values():
        canonicalizer._register_accent_form(v)
        core_by_lower.setdefault(v.casefold(), v)
        core_by_fold.setdefault(ascii_fold(v), v)
    canonicalizer._core_by_lower = core_by_lower
    canonicalizer._core_by_fold = core_by_fold
    canonicalizer._max_core_words = 6

    return canonicalizer


def _clean_vision_label(raw_label: str, canonicalizer: EntityCanonicalizer) -> str:
    """Loại nhiễu và các phần mô hình lặp lại từ câu lệnh."""
    raw_s = str(raw_label or "").replace("```json", "").replace("```", "").strip()
    if not raw_s or _NON_VI_SCRIPT_RE.search(raw_s):
        return ""
    low_s = raw_s.casefold()
    if low_s in _VISION_FILLER_EXACT or any(echo in low_s for echo in _TEMPLATE_ECHO_TERMS):
        return ""
    cleaned = canonicalize_phrase(raw_s)
    if not cleaned or cleaned.casefold() in _VISION_FILLER_EXACT or is_noise_or_generic(cleaned):
        return ""
    matched = canonicalizer.match_core_entity(cleaned)
    if matched and not is_noise_or_generic(matched):
        return matched
    if len(cleaned.split()) > 4 or not has_vietnamese_diacritics(cleaned):
        return ""
    return cleaned


@dataclass(frozen=True, slots=True)
class _Prediction:
    raw: str
    primary: str
    objects: tuple[str, ...]


def _predictions(paths: list[Path], vocabulary: EntityCanonicalizer) -> dict[str, _Prediction]:
    predictions = {}
    for path in paths:
        if not path.is_file():
            continue
        for row in read_jsonl(path):
            iid = str(row.get("item_id") or "").strip()
            if not iid:
                continue
            raw = str(row.get("vision_primary") or "")
            objects = tuple(
                _clean_vision_label(part, vocabulary)
                for value in row.get("vision_objects") or []
                for part in str(value).split(",")
            )
            predictions[iid] = _Prediction(normalize_nfc(raw), _clean_vision_label(raw, vocabulary), objects)
    return predictions


def _filter_predictions(
    predictions: dict[str, _Prediction], gallery: list[Row], known: dict[str, Row], threshold: int,
) -> dict[str, _Prediction]:
    """Mỗi nhãn chỉ được tính một lần trên mỗi ảnh, dù xuất hiện ở nhiều vị trí."""
    original = {row["item_id"]: row.get("primary_entity_name") or "" for row in gallery}
    counts: Counter[str] = Counter()
    agree: Counter[str] = Counter()
    disagree: Counter[str] = Counter()
    for iid, prediction in predictions.items():
        label = prediction.primary.casefold()
        if label:
            votes = agree if label == original.get(iid, "").casefold() else disagree
            votes[label] += 1
        counts.update({x for x in (prediction.primary, *prediction.objects) if x and make_entity_id(x) not in known})
    collapsed = {
        label for label, count in disagree.items()
        if count >= 20 and agree[label] / (agree[label] + count) < 0.12
    }

    def accepted(name: str) -> bool:
        if not name or name.casefold() in collapsed:
            return False
        return make_entity_id(name) in known or counts[name] >= threshold

    selected = {}
    for iid, prediction in predictions.items():
        primary = prediction.primary if accepted(prediction.primary) else ""
        objects = tuple(x for x in prediction.objects if x != primary and accepted(x))[:2]
        selected[iid] = _Prediction(prediction.raw, primary, objects)
    return selected


def _vision_link(item: Row, name: str, role: str, raw: str) -> Row:
    eid = make_entity_id(name)
    return {
        "link_id": stable_id("lnk_", item["item_id"], eid, role),
        "item_id": item["item_id"],
        "asset_id": item["asset_id"],
        "entity_id": eid,
        "canonical_name": name,
        "role": role,
        "source_field": "vision_vlm_t4",
        "raw_surface": raw or name,
        "status": "VISION_CORRECTED" if role == "PRIMARY_SUBJECT" else "VISION_ADDED",
    }


@dataclass(slots=True)
class _Merge:
    known: dict[str, Row]
    names: dict[str, str] = field(default_factory=dict)
    aliases: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    categories: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    assets: Counter[str] = field(default_factory=Counter)
    copies: Counter[str] = field(default_factory=Counter)
    stats: Counter[str] = field(default_factory=Counter)

    def __post_init__(self) -> None:
        for eid, row in self.known.items():
            self.names[eid] = row["canonical_name"]
            self.aliases[eid].update(row.get("aliases") or ())

    def _allow_correction(self, item: Row, reasons: set[str], eid: str) -> bool:
        if not item.get("primary_entity_id") or "MISSING_VQA_DISK_IMAGE" in reasons:
            return True
        cats = self.known.get(eid, {}).get("categories")
        cat = item.get("category")
        return "FALLBACK_ANNOTATION" in reasons and (not cat or not cats or cat in cats)

    def reconcile(self, item: Row, links: list[Row], reasons: set[str], pred: _Prediction) -> list[Row]:
        """Chỉ bổ sung vật thể khi nhãn chính đã được xác nhận hoặc được phép sửa."""
        self.stats["vision_records_matched"] += 1
        if not pred.primary:
            return links
        eid = make_entity_id(pred.primary)
        if eid == item.get("primary_entity_id"):
            self.stats["vision_confirmed_primary"] += 1
            if links:
                links[0]["status"] = "VISION_CONFIRMED"
        elif self._allow_correction(item, reasons, eid):
            self.stats["vision_corrected_primary"] += 1
            self.names.setdefault(eid, pred.primary)
            links = [_vision_link(item, pred.primary, "PRIMARY_SUBJECT", pred.raw), *links]
        else:
            self.stats["vision_disagreed_high_q1"] += 1
            return links
        if pred.raw and pred.raw != pred.primary and len(pred.raw.split()) <= 5:
            self.aliases[eid].add(pred.raw)
        for name in pred.objects:
            self.names.setdefault(make_entity_id(name), name)
            links.append(_vision_link(item, name, "CULTURAL_OBJECT", name))
        return links

    def count_links(self, links: list[Row], copies: int, category: str) -> list[Row]:
        unique: dict[str, Row] = {}
        for link in links:
            unique.setdefault(link["entity_id"], link)
        for eid in unique:
            self.assets[eid] += 1
            self.copies[eid] += copies
            if category:
                self.categories[eid][category] += 1
        return list(unique.values())

    def catalog(self) -> list[Row]:
        merged_entities: list[dict[str, Any]] = []
        for eid, u_cnt in self.assets.items():
            base_ent = self.known.get(eid)
            cname = self.names[eid]
            cats = [c for c, _ in self.categories[eid].most_common()]
            aliases = sorted(a for a in self.aliases.get(eid, set()) if a and a != cname)[:25]
            merged_entities.append(
                {
                    "entity_id": eid,
                    "canonical_name": cname,
                    "entity_type": base_ent["entity_type"] if base_ent else "cultural_entity",
                    "primary_category": cats[0] if cats else (base_ent.get("primary_category") if base_ent else ""),
                    "categories": cats or (base_ent.get("categories") if base_ent else []),
                    "aliases": aliases,
                    "kb_description": base_ent.get("kb_description") if base_ent else None,
                    "kb_cultural_significance": base_ent.get("kb_cultural_significance") if base_ent else None,
                    "unique_asset_count": u_cnt,
                    "occurrence_count": self.copies[eid],
                    "status": "VISION_ENHANCED" if self.stats["vision_records_matched"] > 0 else "CANONICAL_CANDIDATE",
                }
            )
        merged_entities.sort(key=lambda r: (-r["unique_asset_count"], r["canonical_name"]))

        return merged_entities


def _merge_tables(base: CatalogTables, state: _Merge, predictions: dict[str, _Prediction]) -> CatalogTables:
    result = CatalogTables(image_assets=base.image_assets, audit_queue=base.audit_queue)
    by_item: dict[str, list[Row]] = defaultdict(list)
    for link in base.item_entity_links:
        by_item[link["item_id"]].append(link.copy())
    audit = {row["item_id"]: set(row.get("reasons") or []) for row in base.audit_queue}
    copies = {a["asset_id"]: int(a.get("duplicate_count") or 1) for a in base.image_assets}
    general = {g["item_id"]: g for g in base.general_info_table}
    embeddings = {e["item_id"]: e for e in base.embedding_inputs}

    for item in base.gallery_items:
        iid = item["item_id"]
        links = by_item.get(iid, [])
        if iid in predictions:
            links = state.reconcile(item, links, audit.get(iid, set()), predictions[iid])
        links = state.count_links(links, copies.get(item["asset_id"], 1), item.get("category") or "")
        result.item_entity_links.extend(links)
        identity = {
            "primary_entity_id": links[0]["entity_id"] if links else None,
            "primary_entity_name": links[0]["canonical_name"] if links else "",
            "entity_ids": [link["entity_id"] for link in links],
        }
        names = [link["canonical_name"] for link in links]
        searchable = bool(item.get("decode_ok") and identity["primary_entity_id"])
        result.gallery_items.append({**item, **identity, "entity_names": names, "is_searchable": searchable})
        result.general_info_table.append({**general[iid], **identity})
        result.embedding_inputs.append({**embeddings[iid], **identity, "entity_names": names})
    result.entities = state.catalog()
    return result


def merge_vision_entities(
    *,
    base_catalog_dir: Path,
    vision_jsonl_paths: list[Path],
    output_dir: Path,
    min_new_entity_support: int = 5,
) -> dict[str, Any]:
    """Hợp nhất dự đoán thị giác với danh mục và giữ khóa liên kết ổn định."""
    folder = base_catalog_dir.resolve()
    base = CatalogTables.read(folder)
    summary = json.loads((folder / "SUMMARY.json").read_text(encoding="utf-8"))
    state = _Merge({row["entity_id"]: row for row in base.entities})
    predictions = _predictions(vision_jsonl_paths, _vocabulary(base.entities))
    filtered = _filter_predictions(predictions, base.gallery_items, state.known, min_new_entity_support)
    tables = _merge_tables(base, state, filtered)
    stats = state.stats
    summary.update(
        {
            "schema_version": "cs406-entity-catalog-v2-vision",
            "canonical_entities_total": len(tables.entities),
            "primary_subject_entities": len({g["primary_entity_id"] for g in tables.gallery_items if g.get("primary_entity_id")}),
            "total_entity_links": len(tables.item_entity_links),
            "vision_records_matched": stats["vision_records_matched"],
            "vision_confirmed_primary": stats["vision_confirmed_primary"],
            "vision_corrected_primary": stats["vision_corrected_primary"],
            "vision_disagreed_high_q1": stats["vision_disagreed_high_q1"],
            "top_20_entities": tables.top_entities(),
        }
    )
    tables.publish(output_dir.resolve(), summary)
    return summary
