"""Pipeline CPU offline tao bo Entity chuan, bang JSONL co ID va chong trung anh."""

from __future__ import annotations

import hashlib
import json
import mimetypes
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

from .entity_canonicalizer import (
    EntityCanonicalizer,
    build_folder_consensus,
    normalize_nfc,
    pick_identification_qa,
)

DATASET_REVISION = "cc8be7959e9667e9802053bc7f50677f70ea5730"
DEFAULT_GALLERY_SEED = "cs406-viet-cultural-vqa-entity-v1"
IMAGE_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"})


def _sha256_file(path: Path) -> tuple[str, int]:
    """Tinh SHA-256 va kich thuoc file bang doc luong it RAM."""
    hasher = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            hasher.update(chunk)
            size += len(chunk)
    return hasher.hexdigest(), size


def _inspect_image(path: Path) -> tuple[int, int, str, bool]:
    """Giai ma khung anh dau va chuan hoa MPO MIME / kich thuoc hien thi EXIF."""
    guessed_mime, _ = mimetypes.guess_type(path.name)
    mime = guessed_mime or "application/octet-stream"
    try:
        with path.open("rb") as head_f:
            head = head_f.read(16)
        with Image.open(path) as img:
            img.seek(0)
            img.load()
            width, height = img.size
            orient = img.getexif().get(274) if hasattr(img, "getexif") else None
            if orient in (5, 6, 7, 8):
                width, height = height, width
            fmt = (img.format or "").lower()
            if fmt:
                if fmt in ("jpg", "jpeg") or (fmt == "mpo" and head.startswith(b"\xff\xd8\xff")):
                    mime = "image/jpeg"
                else:
                    mime = Image.MIME.get(img.format) or f"image/{fmt}"
            if width > 0 and height > 0:
                return width, height, mime, True
    except (UnidentifiedImageError, OSError, ValueError):
        pass
    return 0, 0, mime, False


def _stable_id(prefix: str, *parts: str) -> str:
    """Tao ma dinh danh 32 ky tu bat bien tu chuoi khoa."""
    payload = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return prefix + hashlib.sha256(payload).hexdigest()[:32]


def _normalize_rel_path(raw_path: str) -> str:
    """Chuan hoa duong dan tuong doi bo tien to data/."""
    cleaned = raw_path.replace("\\", "/").strip()
    if cleaned.startswith("data/"):
        return cleaned[len("data/") :]
    return cleaned


def _safe_within(root: Path, candidate: Path) -> Path:
    """Chan path traversal ra ngoai thu muc goc duoc phep."""
    resolved_root = root.resolve()
    resolved_candidate = candidate.resolve()
    if not resolved_candidate.is_relative_to(resolved_root):
        raise ValueError(f"PATH_OUTSIDE_DATASET_ROOT: {candidate}")
    return resolved_candidate


def _load_split_map(dataset_root: Path) -> dict[str, set[str]]:
    """Nap anh xa duong dan anh -> tap split goc tu splits/*.json."""
    split_map: dict[str, set[str]] = defaultdict(set)
    splits_dir = dataset_root / "splits"
    if not splits_dir.is_dir():
        return split_map
    for split_name, filename in (("train", "train_data.json"), ("val", "val_data.json"), ("test", "test_data.json")):
        path = splits_dir / filename
        if not path.is_file():
            continue
        rows = json.loads(path.read_text(encoding="utf-8"))
        for row in rows:
            rel = _normalize_rel_path(str(row.get("image_path") or ""))
            if rel:
                split_map[rel].add(split_name)
    return split_map


def _choose_safe_split(upstream_splits: set[str], asset_id: str) -> str:
    """Khoa moi asset_id vao duy nhat mot split de tranh ro ri trung lap."""
    if len(upstream_splits) == 1:
        return next(iter(upstream_splits))
    if "test" in upstream_splits:
        return "test"
    if "val" in upstream_splits:
        return "val"
    if "train" in upstream_splits:
        return "train"
    hex_part = asset_id.split(":", 1)[1] if ":" in asset_id else asset_id[2:]
    bucket = int(hex_part[:8], 16) % 20
    if bucket < 14:
        return "train"
    if bucket < 17:
        return "val"
    return "test"


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Ghi tep JSONL UTF-8 va tra ve byte size + SHA-256."""
    content = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(content)
    tmp.replace(path)
    return {"path": path.name, "rows": len(rows), "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def build_cultural_entity_catalog(
    dataset_root: Path,
    output_dir: Path,
    *,
    dataset_revision: str = DATASET_REVISION,
    gallery_seed: str = DEFAULT_GALLERY_SEED,
    min_entity_support: int = 3,
    prior_assets_path: Path | None = None,
) -> dict[str, Any]:
    """Chay pipeline chuan hoa Entity, chong trung SHA-256 va xuat 7 bang JSONL co ID."""
    root = dataset_root.resolve()
    images_dir = _safe_within(root, root / "images")
    vqa_path = _safe_within(root, root / "annotations" / "vietnamese_vqa_dataset.json")
    if not images_dir.is_dir():
        raise ValueError(f"MISSING_IMAGES_DIR: {images_dir}")
    if not vqa_path.is_file():
        raise ValueError(f"MISSING_VQA_ANNOTATIONS: {vqa_path}")

    kb_path = root / "cultural_kb" / "vietnamese_cultural_knowledge.json"
    kb_data = json.loads(kb_path.read_text(encoding="utf-8")) if kb_path.is_file() else {}
    vqa_records: list[dict[str, Any]] = json.loads(vqa_path.read_text(encoding="utf-8"))
    split_map = _load_split_map(root)

    cached_by_rel: dict[str, dict[str, Any]] = {}
    if prior_assets_path and prior_assets_path.is_file():
        for line in prior_assets_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            for uri in row.get("all_blob_uris") or []:
                cached_by_rel[uri] = row

    vqa_by_path: dict[str, dict[str, Any]] = {}
    for row in vqa_records:
        rel = _normalize_rel_path(str(row.get("image_path") or ""))
        if rel:
            vqa_by_path[rel] = row

    folder_consensus = build_folder_consensus(vqa_records)
    canonicalizer = EntityCanonicalizer(kb_data=kb_data, folder_consensus=folder_consensus)
    canonicalizer.fit_core_vocabulary(vqa_records, min_support=min_entity_support)
    gallery_id = "gal_" + hashlib.sha256(f"{dataset_revision}:{gallery_seed}".encode("utf-8")).hexdigest()[:24]

    disk_files = sorted(
        p for p in images_dir.rglob("*") if p.is_file() and p.suffix.casefold() in IMAGE_EXTENSIONS
    )
    if not disk_files:
        raise ValueError(f"NO_IMAGE_FILES_FOUND: {images_dir}")

    assets_by_sha: dict[str, dict[str, Any]] = {}
    occurrences_by_sha: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for img_path in disk_files:
        _safe_within(root, img_path)
        rel = img_path.relative_to(root).as_posix()
        cached = cached_by_rel.get(rel)
        stat_size = img_path.stat().st_size
        if cached and cached.get("byte_size") == stat_size and cached.get("sha256"):
            sha = str(cached["sha256"])
            byte_size = stat_size
            asset_id = str(cached["asset_id"])
            if sha not in assets_by_sha:
                assets_by_sha[sha] = {
                    "asset_id": asset_id,
                    "sha256": sha,
                    "byte_size": byte_size,
                    "mime_type": str(cached["mime_type"]),
                    "width": int(cached["width"]),
                    "height": int(cached["height"]),
                    "decode_ok": bool(cached["decode_ok"]),
                    "canonical_blob_uri": rel,
                }
        else:
            sha, byte_size = _sha256_file(img_path)
            asset_id = f"a_{sha[:32]}"
            if sha not in assets_by_sha:
                width, height, mime, decode_ok = _inspect_image(img_path)
                assets_by_sha[sha] = {
                    "asset_id": asset_id,
                    "sha256": sha,
                    "byte_size": byte_size,
                    "mime_type": mime,
                    "width": width,
                    "height": height,
                    "decode_ok": decode_ok,
                    "canonical_blob_uri": rel,
                }
        parts = rel.split("/")
        folder_cat = parts[1] if len(parts) >= 3 else ""
        folder_kw = normalize_nfc(parts[2]) if len(parts) >= 4 else ""
        occurrences_by_sha[sha].append(
            {
                "rel": rel,
                "folder_cat": folder_cat,
                "folder_kw": folder_kw,
                "vqa": vqa_by_path.get(rel),
                "splits": split_map.get(rel, set()),
            }
        )

    image_assets_rows: list[dict[str, Any]] = []
    gallery_items_rows: list[dict[str, Any]] = []
    item_entity_links_rows: list[dict[str, Any]] = []
    general_info_rows: list[dict[str, Any]] = []
    embedding_inputs_rows: list[dict[str, Any]] = []
    audit_queue_rows: list[dict[str, Any]] = []

    entity_asset_counts: Counter[str] = Counter()
    entity_occurrence_counts: Counter[str] = Counter()
    stats = Counter()

    for sha in sorted(assets_by_sha):
        asset = assets_by_sha[sha]
        asset_id = asset["asset_id"]
        occ_list = occurrences_by_sha[sha]
        item_id = _stable_id("itm_", gallery_id, asset_id)

        all_uris = [o["rel"] for o in occ_list]
        image_assets_rows.append(
            {
                "asset_id": asset_id,
                "sha256": sha,
                "byte_size": asset["byte_size"],
                "mime_type": asset["mime_type"],
                "width": asset["width"],
                "height": asset["height"],
                "decode_ok": asset["decode_ok"],
                "canonical_blob_uri": asset["canonical_blob_uri"],
                "duplicate_count": len(all_uris),
                "all_blob_uris": all_uris,
            }
        )
        if len(all_uris) > 1:
            stats["duplicate_groups"] += 1
            stats["extra_duplicate_files"] += len(all_uris) - 1

        cats = sorted({(o["vqa"] or {}).get("category") or o["folder_cat"] for o in occ_list if ((o["vqa"] or {}).get("category") or o["folder_cat"])})
        upstream_splits = sorted({s for o in occ_list for s in o["splits"]})
        dup_across_splits = len(upstream_splits) > 1
        dup_across_cats = len(cats) > 1
        if dup_across_splits:
            stats["duplicate_across_splits"] += 1
        if dup_across_cats:
            stats["duplicate_across_categories"] += 1
        safe_split = _choose_safe_split(set(upstream_splits), asset_id)

        # Chon ban ghi VQA dai dien tot nhat (uu tien high quality co VQA)
        rep = next(
            (o for o in occ_list if o["vqa"] and (o["vqa"].get("metadata") or {}).get("annotation_quality") != "fallback"),
            next((o for o in occ_list if o["vqa"]), occ_list[0]),
        )
        vqa_row = rep["vqa"]
        has_vqa = vqa_row is not None
        meta = (vqa_row or {}).get("metadata") or {}
        vqa_quality = str(meta.get("annotation_quality") or ("missing_vqa" if not has_vqa else "unknown"))
        is_fallback = vqa_quality == "fallback"
        category = str((vqa_row or {}).get("category") or rep["folder_cat"])
        keyword = str((vqa_row or {}).get("keyword") or rep["folder_kw"])
        q1_q, q1_a, q2_q, q2_a = pick_identification_qa(vqa_row) if vqa_row else ("", "", "", "")
        prim_objs = ((vqa_row or {}).get("cultural_context") or {}).get("primary_cultural_objects") or []

        links, audit_reasons = canonicalizer.extract_for_record(
            category=category,
            keyword=keyword,
            q1_answer=q1_a,
            primary_cultural_objects=prim_objs,
            is_fallback=is_fallback,
            has_vqa=has_vqa,
        )
        if not asset["decode_ok"]:
            audit_reasons.append("INVALID_IMAGE_DECODE")
        if dup_across_cats:
            audit_reasons.append("DUPLICATE_ACROSS_CATEGORIES")
        if dup_across_splits:
            audit_reasons.append("DUPLICATE_ACROSS_SPLITS")

        # Tinh occurrence count tu tat ca ban sao tro vao thuc the nay
        item_entity_ids = [lnk.entity_id for lnk in links]
        item_entity_names = [lnk.canonical_name for lnk in links]
        for eid in set(item_entity_ids):
            entity_asset_counts[eid] += 1
            entity_occurrence_counts[eid] += len(occ_list)

        primary_link = links[0] if links else None
        primary_eid = primary_link.entity_id if primary_link else None
        primary_ename = primary_link.canonical_name if primary_link else ""

        for lnk in links:
            item_entity_links_rows.append(
                {
                    "link_id": _stable_id("lnk_", item_id, lnk.entity_id, lnk.role),
                    "item_id": item_id,
                    "asset_id": asset_id,
                    "entity_id": lnk.entity_id,
                    "canonical_name": lnk.canonical_name,
                    "role": lnk.role,
                    "source_field": lnk.source_field,
                    "raw_surface": lnk.raw_surface,
                    "status": lnk.status,
                }
            )

        source_sample_uids = [hashlib.sha256(u.encode("utf-8")).hexdigest() for u in all_uris]
        source_image_ids = [str((o["vqa"] or {}).get("image_id") or Path(o["rel"]).stem) for o in occ_list]

        gallery_items_rows.append(
            {
                "item_id": item_id,
                "gallery_id": gallery_id,
                "asset_id": asset_id,
                "primary_entity_id": primary_eid,
                "primary_entity_name": primary_ename,
                "entity_ids": item_entity_ids,
                "entity_names": item_entity_names,
                "category": category,
                "categories_all": cats,
                "upstream_splits": upstream_splits,
                "safe_group_split": safe_split,
                "has_duplicate_across_splits": dup_across_splits,
                "has_duplicate_across_categories": dup_across_cats,
                "has_vqa": has_vqa,
                "vqa_quality": vqa_quality,
                "decode_ok": asset["decode_ok"],
                "source_sample_uids": source_sample_uids,
                "source_image_keys": all_uris,
                "is_searchable": bool(asset["decode_ok"] and primary_eid),
            }
        )

        general_info_rows.append(
            {
                "item_id": item_id,
                "asset_id": asset_id,
                "source_image_ids": source_image_ids,
                "source_image_keys": all_uris,
                "category": category,
                "primary_entity_id": primary_eid,
                "primary_entity_name": primary_ename,
                "entity_ids": item_entity_ids,
                "q1_question": q1_q or "Đây là gì?",
                "q1_answer": q1_a or primary_ename,
                "q2_question": q2_q or "Hình ảnh này thể hiện điều gì?",
                "q2_answer": q2_a or (f"Hình ảnh minh họa chủ đề {primary_ename}." if primary_ename else ""),
                "status": "FROM_VQA" if has_vqa and not is_fallback else "NEEDS_REVIEW",
            }
        )

        lexical_parts = [p for p in [*item_entity_names, q1_a, q2_a] if p]
        embedding_inputs_rows.append(
            {
                "item_id": item_id,
                "asset_id": asset_id,
                "blob_uri": asset["canonical_blob_uri"],
                "safe_group_split": safe_split,
                "category": category,
                "primary_entity_id": primary_eid,
                "primary_entity_name": primary_ename,
                "entity_ids": item_entity_ids,
                "entity_names": item_entity_names,
                "lexical_text": " | ".join(dict.fromkeys(lexical_parts)),
                "is_embedding_ready": bool(asset["decode_ok"] and primary_eid),
            }
        )

        if audit_reasons:
            stats["audit_flagged_items"] += 1
            for r in audit_reasons:
                stats[f"audit_{r}"] += 1
            audit_queue_rows.append(
                {
                    "item_id": item_id,
                    "asset_id": asset_id,
                    "canonical_blob_uri": asset["canonical_blob_uri"],
                    "reasons": audit_reasons,
                    "category": category,
                    "folder_keyword": keyword,
                    "q1_raw": q1_a,
                    "proposed_entity_id": primary_eid,
                    "proposed_entity_name": primary_ename,
                }
            )

    entities_rows = canonicalizer.build_catalog(
        entity_asset_counts=dict(entity_asset_counts),
        entity_occurrence_counts=dict(entity_occurrence_counts),
    )

    out = output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)

    file_records = {
        "entities.jsonl": _write_jsonl(out / "entities.jsonl", entities_rows),
        "image_assets.jsonl": _write_jsonl(out / "image_assets.jsonl", image_assets_rows),
        "gallery_items.jsonl": _write_jsonl(out / "gallery_items.jsonl", gallery_items_rows),
        "item_entity_links.jsonl": _write_jsonl(out / "item_entity_links.jsonl", item_entity_links_rows),
        "general_info_table.jsonl": _write_jsonl(out / "general_info_table.jsonl", general_info_rows),
        "embedding_inputs.jsonl": _write_jsonl(out / "embedding_inputs.jsonl", embedding_inputs_rows),
        "audit_queue.jsonl": _write_jsonl(out / "audit_queue.jsonl", audit_queue_rows),
    }

    split_dist = Counter(r["safe_group_split"] for r in gallery_items_rows)
    primary_count = len({r["primary_entity_id"] for r in gallery_items_rows if r["primary_entity_id"]})
    searchable_count = sum(1 for r in gallery_items_rows if r["is_searchable"])

    summary = {
        "schema_version": "cs406-entity-catalog-v1",
        "gallery_id": gallery_id,
        "dataset_revision": dataset_revision,
        "disk_image_files": len(disk_files),
        "unique_assets": len(image_assets_rows),
        "vqa_records_loaded": len(vqa_records),
        "canonical_entities_total": len(entities_rows),
        "primary_subject_entities": primary_count,
        "total_entity_links": len(item_entity_links_rows),
        "searchable_items": searchable_count,
        "safe_group_split_counts": dict(split_dist),
        "duplicate_groups": stats["duplicate_groups"],
        "extra_duplicate_files": stats["extra_duplicate_files"],
        "duplicate_across_splits": stats["duplicate_across_splits"],
        "duplicate_across_categories": stats["duplicate_across_categories"],
        "audit_flagged_items": stats["audit_flagged_items"],
        "audit_reason_counts": {k[len("audit_") :]: v for k, v in sorted(stats.items()) if k.startswith("audit_")},
        "top_20_entities": [
            {
                "entity_id": e["entity_id"],
                "canonical_name": e["canonical_name"],
                "entity_type": e["entity_type"],
                "unique_asset_count": e["unique_asset_count"],
            }
            for e in entities_rows[:20]
        ],
    }

    summary_bytes = (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    (out / "SUMMARY.json").write_bytes(summary_bytes)
    manifest = {
        "schema_version": "cs406-entity-catalog-v1",
        "gallery_id": gallery_id,
        "dataset_revision": dataset_revision,
        "files": file_records,
        "summary_sha256": hashlib.sha256(summary_bytes).hexdigest(),
    }
    (out / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "READY").write_text("READY\n", encoding="utf-8")
    return summary
