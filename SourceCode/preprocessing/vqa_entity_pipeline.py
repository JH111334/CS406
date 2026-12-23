"""Kiểm kê ngoại tuyến ảnh và nhãn VQA theo nhóm trùng SHA-256."""

from __future__ import annotations

import hashlib
import json
import mimetypes
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

from .catalog_io import CatalogTables, Row, read_jsonl, stable_id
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


@dataclass(slots=True)
class _Group:
    asset: Row
    copies: list[Row] = field(default_factory=list)

    def representative(self) -> Row:
        """Ưu tiên bản đầy đủ, sau đó đến bản có nhãn dự phòng."""
        annotated = [o for o in self.copies if o["vqa"]]
        for copy in annotated:
            if (copy["vqa"].get("metadata") or {}).get("annotation_quality") != "fallback":
                return copy
        return annotated[0] if annotated else self.copies[0]


def _asset(path: Path, rel: str, sha: str, size: int, cached: Row | None) -> Row:
    asset_id = f"a_{sha[:32]}"
    if cached and cached.get("sha256") == sha and cached.get("byte_size") == size:
        asset_id = str(cached["asset_id"])
        width, height = int(cached["width"]), int(cached["height"])
        mime, decode_ok = str(cached["mime_type"]), bool(cached["decode_ok"])
    else:
        width, height, mime, decode_ok = _inspect_image(path)
    return {
        "asset_id": asset_id,
        "sha256": sha,
        "byte_size": size,
        "mime_type": mime,
        "width": width,
        "height": height,
        "decode_ok": decode_ok,
        "canonical_blob_uri": rel,
    }


def _group_assets(
    root: Path, images_dir: Path, records: list[Row], prior_assets_path: Path | None,
) -> dict[str, _Group]:
    cached = {}
    if prior_assets_path and prior_assets_path.is_file():
        cached = {uri: row for row in read_jsonl(prior_assets_path) for uri in row.get("all_blob_uris") or []}
    split_map = _load_split_map(root)
    vqa_by_path = {_normalize_rel_path(str(row.get("image_path") or "")): row for row in records}
    groups: dict[str, _Group] = {}
    for img_path in sorted(images_dir.rglob("*")):
        if not img_path.is_file() or img_path.suffix.casefold() not in IMAGE_EXTENSIONS:
            continue
        _safe_within(root, img_path)
        rel = img_path.relative_to(root).as_posix()
        # Nội dung có thể thay đổi dù dung lượng tệp vẫn giữ nguyên.
        sha, size = _sha256_file(img_path)
        if sha not in groups:
            groups[sha] = _Group(_asset(img_path, rel, sha, size, cached.get(rel)))
        parts = rel.split("/")
        folder_cat = parts[1] if len(parts) >= 3 else ""
        folder_kw = normalize_nfc(parts[2]) if len(parts) >= 4 else ""
        groups[sha].copies.append(
            {
                "rel": rel,
                "folder_cat": folder_cat,
                "folder_kw": folder_kw,
                "vqa": vqa_by_path.get(rel),
                "splits": split_map.get(rel, set()),
            }
        )

    if not groups:
        raise ValueError(f"NO_IMAGE_FILES_FOUND: {images_dir}")
    return groups


@dataclass(slots=True)
class _CatalogBuilder:
    gallery_id: str
    canonicalizer: EntityCanonicalizer
    tables: CatalogTables = field(default_factory=CatalogTables)
    stats: Counter[str] = field(default_factory=Counter)
    asset_counts: Counter[str] = field(default_factory=Counter)
    occurrence_counts: Counter[str] = field(default_factory=Counter)

    def add(self, group: _Group) -> None:
        """Một nhóm ảnh trùng chỉ sinh một mục dù có nhiều đường dẫn nguồn."""
        asset = group.asset
        asset_id = asset["asset_id"]
        item_id = stable_id("itm_", self.gallery_id, asset_id)
        paths = [o["rel"] for o in group.copies]
        self.tables.image_assets.append({**asset, "duplicate_count": len(paths), "all_blob_uris": paths})
        if len(paths) > 1:
            self.stats["duplicate_groups"] += 1
            self.stats["extra_duplicate_files"] += len(paths) - 1
        cats = sorted({(o["vqa"] or {}).get("category") or o["folder_cat"] for o in group.copies} - {""})
        splits = sorted({s for o in group.copies for s in o["splits"]})
        rep = group.representative()
        row = rep["vqa"] or {}
        meta = row.get("metadata") or {}
        quality = str(meta.get("annotation_quality") or ("missing_vqa" if rep["vqa"] is None else "unknown"))
        questions = pick_identification_qa(row) if row else ("", "", "", "")
        category = str(row.get("category") or rep["folder_cat"])
        keyword = str(row.get("keyword") or rep["folder_kw"])
        links, reasons = self.canonicalizer.extract_for_record(
            category=category, keyword=keyword, q1_answer=questions[1],
            primary_cultural_objects=(row.get("cultural_context") or {}).get("primary_cultural_objects") or [],
            is_fallback=quality == "fallback", has_vqa=rep["vqa"] is not None,
        )
        if not asset["decode_ok"]:
            reasons.append("INVALID_IMAGE_DECODE")
        if len(cats) > 1:
            self.stats["duplicate_across_categories"] += 1
            reasons.append("DUPLICATE_ACROSS_CATEGORIES")
        if len(splits) > 1:
            self.stats["duplicate_across_splits"] += 1
            reasons.append("DUPLICATE_ACROSS_SPLITS")
        for eid in {link.entity_id for link in links}:
            self.asset_counts[eid] += 1
            self.occurrence_counts[eid] += len(paths)
        for link in links:
            self.tables.item_entity_links.append({
                "link_id": stable_id("lnk_", item_id, link.entity_id, link.role),
                "item_id": item_id, "asset_id": asset_id, **asdict(link),
            })
        item = {
            "item_id": item_id,
            "gallery_id": self.gallery_id,
            "asset_id": asset_id,
            "primary_entity_id": links[0].entity_id if links else None,
            "primary_entity_name": links[0].canonical_name if links else "",
            "entity_ids": [link.entity_id for link in links],
            "entity_names": [link.canonical_name for link in links],
            "category": category,
            "categories_all": cats,
            "upstream_splits": splits,
            "safe_group_split": _choose_safe_split(set(splits), asset_id),
            "has_duplicate_across_splits": len(splits) > 1,
            "has_duplicate_across_categories": len(cats) > 1,
            "has_vqa": rep["vqa"] is not None,
            "vqa_quality": quality,
            "decode_ok": asset["decode_ok"],
            "source_sample_uids": [hashlib.sha256(u.encode("utf-8")).hexdigest() for u in paths],
            "source_image_keys": paths,
            "is_searchable": bool(asset["decode_ok"] and links and links[0].entity_id),
        }
        self.tables.gallery_items.append(item)
        self._append_context(item, group, questions)
        if reasons:
            self.stats["audit_flagged_items"] += 1
            self.stats.update(f"audit_{r}" for r in reasons)
            self.tables.audit_queue.append({
                "item_id": item_id,
                "asset_id": asset_id,
                "canonical_blob_uri": asset["canonical_blob_uri"],
                "reasons": reasons,
                "category": category,
                "folder_keyword": keyword,
                "q1_raw": questions[1],
                "proposed_entity_id": item["primary_entity_id"],
                "proposed_entity_name": item["primary_entity_name"],
            })

    def _append_context(self, item: Row, group: _Group, questions: tuple[str, str, str, str]) -> None:
        """Nhãn VQA phục vụ kiểm kê, không dùng làm chỉ mục đánh giá truy xuất."""
        q1_q, q1_a, q2_q, q2_a = questions
        primary_ename = item["primary_entity_name"]
        source_image_ids = [str((o["vqa"] or {}).get("image_id") or Path(o["rel"]).stem) for o in group.copies]
        self.tables.general_info_table.append({
            "item_id": item["item_id"],
            "asset_id": item["asset_id"],
            "source_image_ids": source_image_ids,
            "source_image_keys": item["source_image_keys"],
            "category": item["category"],
            "primary_entity_id": item["primary_entity_id"],
            "primary_entity_name": primary_ename,
            "entity_ids": item["entity_ids"],
            "q1_question": q1_q or "Đây là gì?",
            "q1_answer": q1_a or primary_ename,
            "q2_question": q2_q or "Hình ảnh này thể hiện điều gì?",
            "q2_answer": q2_a or (f"Hình ảnh minh họa chủ đề {primary_ename}." if primary_ename else ""),
            "status": "FROM_VQA" if item["has_vqa"] and item["vqa_quality"] != "fallback" else "NEEDS_REVIEW",
        })
        lexical_parts = [p for p in [*item["entity_names"], q1_a, q2_a] if p]
        self.tables.embedding_inputs.append({
            "item_id": item["item_id"],
            "asset_id": item["asset_id"],
            "blob_uri": group.asset["canonical_blob_uri"],
            "safe_group_split": item["safe_group_split"],
            "category": item["category"],
            "primary_entity_id": item["primary_entity_id"],
            "primary_entity_name": primary_ename,
            "entity_ids": item["entity_ids"],
            "entity_names": item["entity_names"],
            "lexical_text": " | ".join(dict.fromkeys(lexical_parts)),
            "is_embedding_ready": item["is_searchable"],
        })

    def summary(self, dataset_revision: str, record_count: int) -> Row:
        items = self.tables.gallery_items
        stats = self.stats
        return {
            "schema_version": "cs406-entity-catalog-v1",
            "gallery_id": self.gallery_id,
            "dataset_revision": dataset_revision,
            "disk_image_files": sum(a["duplicate_count"] for a in self.tables.image_assets),
            "unique_assets": len(self.tables.image_assets),
            "vqa_records_loaded": record_count,
            "canonical_entities_total": len(self.tables.entities),
            "primary_subject_entities": len({r["primary_entity_id"] for r in items if r["primary_entity_id"]}),
            "total_entity_links": len(self.tables.item_entity_links),
            "searchable_items": sum(1 for r in items if r["is_searchable"]),
            "safe_group_split_counts": dict(Counter(r["safe_group_split"] for r in items)),
            "duplicate_groups": stats["duplicate_groups"],
            "extra_duplicate_files": stats["extra_duplicate_files"],
            "duplicate_across_splits": stats["duplicate_across_splits"],
            "duplicate_across_categories": stats["duplicate_across_categories"],
            "audit_flagged_items": stats["audit_flagged_items"],
            "audit_reason_counts": {k[len("audit_"):]: v for k, v in sorted(stats.items()) if k.startswith("audit_")},
            "top_20_entities": self.tables.top_entities(),
        }


def build_cultural_entity_catalog(
    dataset_root: Path,
    output_dir: Path,
    *,
    dataset_revision: str = DATASET_REVISION,
    gallery_seed: str = DEFAULT_GALLERY_SEED,
    min_entity_support: int = 3,
    prior_assets_path: Path | None = None,
) -> dict[str, Any]:
    """Chuẩn hóa thực thể, gộp bản sao theo SHA-256 và xuất bảy bảng JSONL."""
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
    folder_consensus = build_folder_consensus(vqa_records)
    canonicalizer = EntityCanonicalizer(kb_data=kb_data, folder_consensus=folder_consensus)
    canonicalizer.fit_core_vocabulary(vqa_records, min_support=min_entity_support)
    gallery_id = "gal_" + hashlib.sha256(f"{dataset_revision}:{gallery_seed}".encode("utf-8")).hexdigest()[:24]

    groups = _group_assets(root, images_dir, vqa_records, prior_assets_path)
    builder = _CatalogBuilder(gallery_id, canonicalizer)
    for sha in sorted(groups):
        builder.add(groups[sha])
    builder.tables.entities = canonicalizer.build_catalog(dict(builder.asset_counts), dict(builder.occurrence_counts))
    summary = builder.summary(dataset_revision, len(vqa_records))
    builder.tables.publish(output_dir.resolve(), summary)
    return summary
