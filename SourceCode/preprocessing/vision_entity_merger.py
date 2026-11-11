"""Hop nhat ket qua Vision/VLM tu Kaggle T4 voi bo Entity chuan hoa JSONL co ID tai local."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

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


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Doc tep JSONL UTF-8."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_jsonl_atomic(path: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Ghi danh sach JSONL theo kieu atomic va tra ve SHA-256."""
    payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(payload)
    tmp.replace(path)
    return {
        "path": path.name,
        "rows": len(rows),
        "bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def _write_json_atomic(path: Path, payload: Any) -> dict[str, Any]:
    """Ghi JSON UTF-8 chuan kieu atomic."""
    raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(raw)
    tmp.replace(path)
    return {
        "path": path.name,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def _stable_link_id(item_id: str, entity_id: str, role: str) -> str:
    """Tao ma link_id 32 ky tu bat bien."""
    raw = json.dumps([item_id, entity_id, role], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return "lnk_" + hashlib.sha256(raw).hexdigest()[:32]


def merge_vision_entities(
    *,
    base_catalog_dir: Path,
    vision_jsonl_paths: list[Path],
    output_dir: Path,
    min_new_entity_support: int = 5,
) -> dict[str, Any]:
    """Hop nhat entity tu mo hinh Vision/VLM vao bang JSONL chuan kem pre-region-veto."""
    base_dir = base_catalog_dir.resolve()
    entities_raw = _read_jsonl(base_dir / "entities.jsonl")
    assets_raw = _read_jsonl(base_dir / "image_assets.jsonl")
    gallery_raw = _read_jsonl(base_dir / "gallery_items.jsonl")
    links_raw = _read_jsonl(base_dir / "item_entity_links.jsonl")
    general_raw = _read_jsonl(base_dir / "general_info_table.jsonl")
    emb_raw = _read_jsonl(base_dir / "embedding_inputs.jsonl")
    audit_raw = _read_jsonl(base_dir / "audit_queue.jsonl")
    base_summary = json.loads((base_dir / "SUMMARY.json").read_text(encoding="utf-8"))

    # Dung lai tu dien loi de chuan hoa dung entity_id bat bien
    canonicalizer = EntityCanonicalizer(kb_data={}, folder_consensus={})
    core_by_fold: dict[str, str] = {}
    core_by_lower: dict[str, str] = {}
    base_entities_by_id: dict[str, dict[str, Any]] = {}
    for row in entities_raw:
        eid = row["entity_id"]
        cname = canonicalize_phrase(row["canonical_name"]) or row["canonical_name"]
        base_entities_by_id[eid] = row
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

    def _clean_vision_label(raw_label: str) -> str:
        """Ap pre-region-veto loai nhieu, CJK, echo prompt va map ve ten entity sach."""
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

    vision_by_item: dict[str, dict[str, Any]] = {}
    for path in vision_jsonl_paths:
        if not path.is_file():
            continue
        for rec in _read_jsonl(path):
            iid = str(rec.get("item_id") or "").strip()
            if iid:
                vision_by_item[iid] = rec

    # Luot 1: Dem tan suat va phat hien nhan mode-collapse cua VLM (disagree >= 20 & agree_rate < 12%)
    gallery_by_item = {row["item_id"]: row for row in gallery_raw}
    new_label_counts: Counter[str] = Counter()
    vlm_agree: Counter[str] = Counter()
    vlm_disagree: Counter[str] = Counter()
    for iid, rec in vision_by_item.items():
        seen_rec: set[str] = set()
        vp = _clean_vision_label(rec.get("vision_primary") or "")
        if vp:
            old_p = (gallery_by_item.get(iid) or {}).get("primary_entity_name") or ""
            if vp.casefold() == old_p.casefold():
                vlm_agree[vp.casefold()] += 1
            else:
                vlm_disagree[vp.casefold()] += 1
            if make_entity_id(vp) not in base_entities_by_id:
                seen_rec.add(vp)
        for x in rec.get("vision_objects") or ():
            for sub in str(x).split(","):
                vo = _clean_vision_label(sub)
                if vo and make_entity_id(vo) not in base_entities_by_id:
                    seen_rec.add(vo)
        for lbl in seen_rec:
            new_label_counts[lbl] += 1

    collapsed_labels: set[str] = {
        lbl
        for lbl, dc in vlm_disagree.items()
        if dc >= 20 and (vlm_agree.get(lbl, 0) / max(vlm_agree.get(lbl, 0) + dc, 1)) < 0.12
    }

    def _accept_vision_label(raw_label: str) -> str:
        cleaned = _clean_vision_label(raw_label)
        if not cleaned or cleaned.casefold() in collapsed_labels:
            return ""
        if make_entity_id(cleaned) in base_entities_by_id:
            return cleaned
        return cleaned if new_label_counts[cleaned] >= min_new_entity_support else ""

    links_by_item: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for lnk in links_raw:
        links_by_item[lnk["item_id"]].append(dict(lnk))
    audit_by_item = {row["item_id"]: set(row.get("reasons") or []) for row in audit_raw}

    # Theo doi entity moi / duoc xac nhan / sua loi tu VLM
    entity_names: dict[str, str] = {eid: row["canonical_name"] for eid, row in base_entities_by_id.items()}
    entity_aliases: dict[str, set[str]] = defaultdict(
        set,
        {eid: set(row.get("aliases") or ()) for eid, row in base_entities_by_id.items()},
    )
    entity_cat_counts: dict[str, Counter[str]] = defaultdict(Counter)
    entity_asset_counts: Counter[str] = Counter()
    entity_occ_counts: Counter[str] = Counter()

    occ_by_asset: dict[str, int] = {a["asset_id"]: int(a.get("duplicate_count") or 1) for a in assets_raw}
    asset_cat_by_item = {g["item_id"]: g.get("category") or "" for g in gallery_raw}

    stats = Counter()
    merged_links: list[dict[str, Any]] = []
    merged_gallery: list[dict[str, Any]] = []
    merged_general: list[dict[str, Any]] = []
    merged_emb: list[dict[str, Any]] = []
    merged_audit: list[dict[str, Any]] = []

    general_by_item = {g["item_id"]: dict(g) for g in general_raw}
    emb_by_item = {e["item_id"]: dict(e) for e in emb_raw}

    for item in gallery_raw:
        iid = item["item_id"]
        aid = item["asset_id"]
        cat = item.get("category") or ""
        item_links = links_by_item.get(iid, [])
        reasons = audit_by_item.get(iid, set())
        vis = vision_by_item.get(iid)

        new_item_links = list(item_links)
        if vis:
            stats["vision_records_matched"] += 1
            v_primary = _accept_vision_label(vis.get("vision_primary") or "")
            raw_v_objs = [sub for x in (vis.get("vision_objects") or []) for sub in str(x).split(",")]
            v_objs = [_accept_vision_label(x) for x in raw_v_objs]
            v_objs = [x for x in v_objs if x and x != v_primary][:2]

            existing_primary_eid = item.get("primary_entity_id")
            is_missing_or_fallback = bool(
                reasons & {"MISSING_VQA_DISK_IMAGE", "FALLBACK_ANNOTATION"}
            ) or not existing_primary_eid

            primary_confirmed = False
            if v_primary:
                v_eid = make_entity_id(v_primary)
                base_info = base_entities_by_id.get(v_eid)
                cat_compatible = True
                if base_info and cat and base_info.get("categories"):
                    cat_compatible = cat in base_info["categories"]

                raw_vp = normalize_nfc(str(vis.get("vision_primary") or ""))
                if v_eid == existing_primary_eid:
                    primary_confirmed = True
                    stats["vision_confirmed_primary"] += 1
                    if new_item_links:
                        new_item_links[0]["status"] = "VISION_CONFIRMED"
                    if raw_vp and raw_vp != v_primary and len(raw_vp.split()) <= 5:
                        entity_aliases[v_eid].add(raw_vp)
                elif (not existing_primary_eid or "MISSING_VQA_DISK_IMAGE" in reasons) or (
                    is_missing_or_fallback and cat_compatible
                ):
                    # Chi ghi de khi thuc su thieu/fallback va tuong thich category
                    primary_confirmed = True
                    stats["vision_corrected_primary"] += 1
                    entity_names.setdefault(v_eid, v_primary)
                    if raw_vp and raw_vp != v_primary and len(raw_vp.split()) <= 5:
                        entity_aliases[v_eid].add(raw_vp)
                    new_item_links = [
                        {
                            "link_id": _stable_link_id(iid, v_eid, "PRIMARY_SUBJECT"),
                            "item_id": iid,
                            "asset_id": aid,
                            "entity_id": v_eid,
                            "canonical_name": v_primary,
                            "role": "PRIMARY_SUBJECT",
                            "source_field": "vision_vlm_t4",
                            "raw_surface": raw_vp or v_primary,
                            "status": "VISION_CORRECTED",
                        }
                    ] + [lnk for lnk in new_item_links if lnk["entity_id"] != v_eid]
                else:
                    # Anh High-VQA khong bi ghi de hay bom link sai tu VLM
                    stats["vision_disagreed_high_q1"] += 1

            if primary_confirmed and v_objs:
                for obj_name in v_objs:
                    o_eid = make_entity_id(obj_name)
                    entity_names.setdefault(o_eid, obj_name)
                    entity_aliases.setdefault(o_eid, set())
                    if all(lnk["entity_id"] != o_eid for lnk in new_item_links):
                        new_item_links.append(
                            {
                                "link_id": _stable_link_id(iid, o_eid, "CULTURAL_OBJECT"),
                                "item_id": iid,
                                "asset_id": aid,
                                "entity_id": o_eid,
                                "canonical_name": obj_name,
                                "role": "CULTURAL_OBJECT",
                                "source_field": "vision_vlm_t4",
                                "raw_surface": obj_name,
                                "status": "VISION_ADDED",
                            }
                        )

        # Dedupe links giu thu tu uu tien
        dedup_links: list[dict[str, Any]] = []
        seen_eids: set[str] = set()
        for lnk in new_item_links:
            eid = lnk["entity_id"]
            if eid in seen_eids:
                continue
            seen_eids.add(eid)
            dedup_links.append(lnk)

        occ_n = occ_by_asset.get(aid, 1)
        for lnk in dedup_links:
            eid = lnk["entity_id"]
            entity_asset_counts[eid] += 1
            entity_occ_counts[eid] += occ_n
            if cat:
                entity_cat_counts[eid][cat] += 1
        merged_links.extend(dedup_links)

        p_eid = dedup_links[0]["entity_id"] if dedup_links else None
        p_name = dedup_links[0]["canonical_name"] if dedup_links else ""
        eids = [lnk["entity_id"] for lnk in dedup_links]
        enames = [lnk["canonical_name"] for lnk in dedup_links]

        g_out = dict(item)
        g_out["primary_entity_id"] = p_eid
        g_out["primary_entity_name"] = p_name
        g_out["entity_ids"] = eids
        g_out["entity_names"] = enames
        g_out["is_searchable"] = bool(g_out.get("decode_ok") and p_eid)
        merged_gallery.append(g_out)

        gen = general_by_item[iid]
        gen["primary_entity_id"] = p_eid
        gen["primary_entity_name"] = p_name
        gen["entity_ids"] = eids
        merged_general.append(gen)

        emb = emb_by_item[iid]
        emb["primary_entity_id"] = p_eid
        emb["primary_entity_name"] = p_name
        emb["entity_ids"] = eids
        emb["entity_names"] = enames
        merged_emb.append(emb)

    for row in audit_raw:
        merged_audit.append(dict(row))

    # Xay lai entities.jsonl cho tat ca entity_id co link thuc te
    merged_entities: list[dict[str, Any]] = []
    for eid, u_cnt in entity_asset_counts.items():
        base_ent = base_entities_by_id.get(eid)
        cname = entity_names[eid]
        cats = [c for c, _ in entity_cat_counts[eid].most_common()]
        aliases = sorted(a for a in entity_aliases.get(eid, set()) if a and a != cname)[:25]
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
                "occurrence_count": entity_occ_counts[eid],
                "status": "VISION_ENHANCED" if stats["vision_records_matched"] > 0 else "CANONICAL_CANDIDATE",
            }
        )
    merged_entities.sort(key=lambda r: (-r["unique_asset_count"], r["canonical_name"]))

    out = output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ready_file = out / "READY"
    if ready_file.is_file():
        ready_file.unlink()

    files_meta = {
        "entities.jsonl": _write_jsonl_atomic(out / "entities.jsonl", merged_entities),
        "image_assets.jsonl": _write_jsonl_atomic(out / "image_assets.jsonl", assets_raw),
        "gallery_items.jsonl": _write_jsonl_atomic(out / "gallery_items.jsonl", merged_gallery),
        "item_entity_links.jsonl": _write_jsonl_atomic(out / "item_entity_links.jsonl", merged_links),
        "general_info_table.jsonl": _write_jsonl_atomic(out / "general_info_table.jsonl", merged_general),
        "embedding_inputs.jsonl": _write_jsonl_atomic(out / "embedding_inputs.jsonl", merged_emb),
        "audit_queue.jsonl": _write_jsonl_atomic(out / "audit_queue.jsonl", merged_audit),
    }

    summary = dict(base_summary)
    summary.update(
        {
            "schema_version": "cs406-entity-catalog-v2-vision",
            "canonical_entities_total": len(merged_entities),
            "primary_subject_entities": len({g["primary_entity_id"] for g in merged_gallery if g.get("primary_entity_id")}),
            "total_entity_links": len(merged_links),
            "vision_records_matched": stats["vision_records_matched"],
            "vision_confirmed_primary": stats["vision_confirmed_primary"],
            "vision_corrected_primary": stats["vision_corrected_primary"],
            "vision_disagreed_high_q1": stats["vision_disagreed_high_q1"],
            "top_20_entities": [
                {
                    "entity_id": e["entity_id"],
                    "canonical_name": e["canonical_name"],
                    "entity_type": e["entity_type"],
                    "unique_asset_count": e["unique_asset_count"],
                }
                for e in merged_entities[:20]
            ],
        }
    )
    sum_meta = _write_json_atomic(out / "SUMMARY.json", summary)
    manifest = {
        "schema_version": "cs406-entity-catalog-v2-vision",
        "gallery_id": summary["gallery_id"],
        "dataset_revision": summary["dataset_revision"],
        "files": files_meta,
        "summary_sha256": sum_meta["sha256"],
    }
    _write_json_atomic(out / "MANIFEST.json", manifest)
    (out / "READY").write_text("READY\n", encoding="utf-8")
    return summary
