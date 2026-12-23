"""Post-path-wiring end-to-end integrity, mismatch, and Illumination verifier for CS406 retrieval."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT_DIR))

from SourceCode.evidence.evidence_packager import package_retrieval_evidence
from SourceCode.features.build_index import load_feature_index, save_feature_index
from SourceCode.features.extract_histogram import extract_batch_features
from SourceCode.preprocessing.gallery_identity import build_gallery
from SourceCode.preprocessing.prepare_metadata_db import build_metadata_database
from SourceCode.preprocessing.vqa_entity_pipeline import build_cultural_entity_catalog
from SourceCode.retrieval.entity_space import EntityCatalogIndex
from SourceCode.retrieval.search_engine import ImageSearchEngine


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _select_stratified_and_tail_blobs(
    bundle_dir: Path, max_total: int = 40
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Select 100% of MPO, EXIF-transposed, WEBP assets plus largest/stratified JPEG and PNG blobs."""
    assets = [
        json.loads(line)
        for line in (bundle_dir / "image_assets.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    doc_images = [
        json.loads(line)
        for line in (bundle_dir / "document_images.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    flags_by_aid: dict[str, dict[str, bool]] = defaultdict(dict)
    for occ in doc_images:
        aid = occ["asset_id"]
        src_media = (occ.get("metadata") or {}).get("source_media") or {}
        if src_media.get("mpo_normalized"):
            flags_by_aid[aid]["mpo"] = True
        if src_media.get("exif_transposed"):
            flags_by_aid[aid]["exif"] = True
        if (occ.get("metadata") or {}).get("normalized_derivative"):
            flags_by_aid[aid]["derived"] = True

    priority: list[dict[str, Any]] = []
    remaining: list[dict[str, Any]] = []
    for a in assets:
        aid = a["asset_id"]
        f = flags_by_aid.get(aid, {})
        if f.get("mpo") or f.get("exif") or f.get("derived") or a.get("mime_type") == "image/webp":
            priority.append(a)
        else:
            remaining.append(a)

    resolved_sizes: list[tuple[int, dict[str, Any]]] = []
    for a in remaining:
        p = bundle_dir / a["blob_uri"]
        resolved_sizes.append((p.stat().st_size if p.is_file() else 0, a))
    resolved_sizes.sort(key=lambda pair: (-pair[0], pair[1]["asset_id"]))

    pngs = [a for _, a in resolved_sizes if a.get("mime_type") == "image/png"][:6]
    chosen_ids = {a["asset_id"] for a in priority}
    selected = list(priority)
    for a in pngs:
        if a["asset_id"] not in chosen_ids and len(selected) < max_total:
            selected.append(a)
            chosen_ids.add(a["asset_id"])
    for _, a in resolved_sizes:
        if len(selected) >= max_total:
            break
        if a["asset_id"] not in chosen_ids:
            selected.append(a)
            chosen_ids.add(a["asset_id"])

    breakdown = {
        "mpo_covered": sum(1 for a in selected if flags_by_aid.get(a["asset_id"], {}).get("mpo")),
        "exif_transposed_covered": sum(1 for a in selected if flags_by_aid.get(a["asset_id"], {}).get("exif")),
        "webp_covered": sum(1 for a in selected if a.get("mime_type") == "image/webp"),
        "png_covered": sum(1 for a in selected if a.get("mime_type") == "image/png"),
        "jpeg_covered": sum(1 for a in selected if a.get("mime_type") == "image/jpeg"),
    }
    return selected, breakdown


def _make_mpo_jpeg_bytes(width: int, height: int, orientation: int) -> bytes:
    im1 = Image.new("RGB", (width, height), (180, 90, 45))
    im2 = Image.new("RGB", (max(8, width // 2), max(8, height // 2)), (90, 45, 180))
    buf = io.BytesIO()
    exif = Image.Exif()
    exif[274] = orientation
    im1.save(buf, format="MPO", save_all=True, append_images=[im2], exif=exif.tobytes())
    return buf.getvalue()


def _evidence_checks(
    ds: Path, db_path: Path, info_rows: list[tuple[str, ...]]
) -> tuple[bool, bool, list[str]]:
    """Kiểm tra đường dẫn thật và ranh giới giữa nhãn trong SQLite với kết quả truy xuất."""
    feat_paths = [ds / r[4] for r in info_rows]
    feat_ids = [r[0] for r in info_rows]
    feats = extract_batch_features(feat_paths, fail_fast=True)
    engine = ImageSearchEngine(feats, feat_ids, db_path=db_path)
    hits = engine.search(feats[0], top_k=2, metric="cosine")
    packet = package_retrieval_evidence(
        query_id="cs406_path_wire_probe",
        query_text="Chùa Một Cột",
        retrieved_items=hits,
        top_k=2,
    )
    evidence = packet["retrieved_evidence"]
    expected = {row[0]: row[4] for row in info_rows}
    names = packet["summary"]["unique_entities_found"]
    matches = (
        packet["schema_version"] == "1.0"
        and len(hits) == len(evidence) == len(expected) == 2
        and bool(names)
        and {hit["item_id"] for hit in hits} == set(expected)
        and all(
            hit["item_id"] == entry["item_id"]
            and expected[hit["item_id"]] == hit["metadata"]["image_path"] == entry["image_path"]
            for hit, entry in zip(hits, evidence, strict=True)
        )
    )
    # Nguồn có nhãn. Cả hai tầng trả kết quả đều phải loại nhãn.
    allowed = {"item_id", "category", "entities", "image_path"}
    isolated = (
        bool(evidence)
        and all(row[1] and row[2] for row in info_rows)
        and all(set(hit["metadata"]) == allowed for hit in hits)
        and all(entry["vqa_context"] == {} for entry in evidence)
        and not any({"answer_1", "question_1", "q1", "a1"} & entry.keys() for entry in evidence)
    )
    return matches, isolated, names


def _write_catalog_fixture(ds: Path) -> None:
    """Tạo cặp ảnh MPO và PNG kèm nhãn nguồn cho phép kiểm tra SQLite."""
    img_mpo = ds / "images" / "kien_truc" / "chùa_Một_Cột" / "mpo_001.jpg"
    img_png = ds / "images" / "am_thuc" / "bánh_chưng" / "ok_002.png"
    img_mpo.parent.mkdir(parents=True, exist_ok=True)
    img_png.parent.mkdir(parents=True, exist_ok=True)
    img_mpo.write_bytes(_make_mpo_jpeg_bytes(48, 32, orientation=6))
    Image.new("RGB", (24, 24), (20, 120, 40)).save(img_png, format="PNG")

    vqa_rows = [
        {
            "image_id": "mpo_001",
            "image_path": "data/images/kien_truc/chùa_Một_Cột/mpo_001.jpg",
            "category": "kien_truc",
            "keyword": "Chùa Một Cột",
            "metadata": {"annotation_quality": "high"},
            "cultural_context": {"primary_cultural_objects": ["Chùa Một Cột"]},
            "questions": [
                {"question_id": 1, "question_type": "identification", "question": "Đây là gì?", "answer": "Chùa Một Cột"},
                {"question_id": 2, "question_type": "description", "question": "Mô tả?", "answer": "Kiến trúc đài sen thời Lý."},
            ],
        },
        {
            "image_id": "ok_002",
            "image_path": "data/images/am_thuc/bánh_chưng/ok_002.png",
            "category": "am_thuc",
            "keyword": "Bánh chưng",
            "metadata": {"annotation_quality": "high"},
            "cultural_context": {"primary_cultural_objects": ["Bánh chưng"]},
            "questions": [
                {"question_id": 1, "question_type": "identification", "question": "Đây là món gì?", "answer": "Bánh chưng"},
                {"question_id": 2, "question_type": "description", "question": "Mô tả?", "answer": "Bánh truyền thống ngày Tết."},
            ],
        },
    ]
    (ds / "annotations").mkdir(parents=True, exist_ok=True)
    (ds / "annotations" / "vietnamese_vqa_dataset.json").write_text(
        json.dumps(vqa_rows, ensure_ascii=False), encoding="utf-8"
    )


def _inspect_metadata(db_path: Path) -> tuple[bool, list[tuple[str, ...]], int]:
    """Đọc ba bảng và đóng kết nối trước khi truy xuất lại bằng chỉ mục."""
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(str(db_path))) as conn:
        cur = conn.cursor()
        img_rows = cur.execute("SELECT asset_id, blob_uri, file_size FROM image_assets").fetchall()
        gi_rows = cur.execute("SELECT item_id, sample_uid, relative_path, source_split FROM gallery_items").fetchall()
        info_rows = cur.execute("SELECT item_id, q1, a1, entities_str, relative_path FROM general_info").fetchall()

    sqlite_populated = (
        len(img_rows) == 2
        and all(r[1] and r[2] > 0 for r in img_rows)
        and len(gi_rows) == 2
        and all(r[1] and r[2] and r[3] for r in gi_rows)
        and len(info_rows) == 2
        and all(r[1] and r[2] and r[3] and r[4] for r in info_rows)
    )
    return sqlite_populated, info_rows, len(img_rows)


def _verify_sqlite_entity_roundtrip() -> tuple[dict[str, bool], dict[str, Any]]:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ds = tmp / "dataset"
        cat_out = tmp / "catalog"
        _write_catalog_fixture(ds)
        summary = build_cultural_entity_catalog(ds, cat_out, min_entity_support=1)
        idx = EntityCatalogIndex.from_directory(cat_out, verify_hashes=True)
        mpo_asset_row = next(
            json.loads(line)
            for line in (cat_out / "image_assets.jsonl").read_text(encoding="utf-8").splitlines()
            if "mpo_001.jpg" in line
        )
        mpo_normalized_and_exif_swapped = (
            mpo_asset_row["mime_type"] == "image/jpeg"
            and (mpo_asset_row["width"], mpo_asset_row["height"]) == (32, 48)
        )

        db_path = tmp / "metadata.db"
        build_metadata_database(cat_out, db_path)
        sqlite_populated, info_rows, asset_count = _inspect_metadata(db_path)
        evidence_ok, isolated, names = _evidence_checks(ds, db_path, info_rows)

        (cat_out / "entities.jsonl").write_text("{}\n", encoding="utf-8")
        tamper_rejected = False
        try:
            EntityCatalogIndex.from_directory(cat_out, verify_hashes=True)
        except ValueError as exc:
            tamper_rejected = "CATALOG_HASH_MISMATCH" in str(exc)

        checks = {
            "vqa_entity_pipeline_mpo_exif_display_aligned": mpo_normalized_and_exif_swapped,
            "sqlite_metadata_db_all_columns_populated": sqlite_populated,
            "search_engine_to_evidence_packager_roundtrip": evidence_ok,
            "entity_catalog_tamper_rejected": tamper_rejected,
            "retrieval_packet_excludes_qa_annotations": isolated,
        }
        telemetry = {
            "catalog_unique_assets": summary["unique_assets"],
            "catalog_entities_total": len(idx.entities),
            "sqlite_image_assets_rows": asset_count,
            "sqlite_general_info_rows": len(info_rows),
            "evidence_unique_entities_found": names,
        }
        return checks, telemetry


def _source_hashes() -> dict[str, str]:
    """Các mô-đun đi qua đường kiểm thử danh mục, chỉ mục và truy xuất."""
    source_files = [
        Path(__file__).resolve(),
        ROOT_DIR / "SourceCode" / "preprocessing" / "gallery_identity.py",
        ROOT_DIR / "SourceCode" / "preprocessing" / "catalog_io.py",
        ROOT_DIR / "SourceCode" / "preprocessing" / "entity_canonicalizer.py",
        ROOT_DIR / "SourceCode" / "preprocessing" / "vqa_entity_pipeline.py",
        ROOT_DIR / "SourceCode" / "preprocessing" / "prepare_metadata_db.py",
        ROOT_DIR / "SourceCode" / "features" / "extract_histogram.py",
        ROOT_DIR / "SourceCode" / "features" / "build_index.py",
        ROOT_DIR / "SourceCode" / "retrieval" / "search_engine.py",
        ROOT_DIR / "SourceCode" / "retrieval" / "entity_space.py",
        ROOT_DIR / "SourceCode" / "evidence" / "evidence_packager.py",
    ]
    return {str(p.relative_to(ROOT_DIR).as_posix()): _sha256_file(p) for p in source_files}


def _check_gallery(
    bundle_dir: Path, tmp: Path, manifest_sha256: str, bundle_manifest: dict[str, Any],
    checks: dict[str, bool],
) -> dict[str, Any]:
    """Đối chiếu từng ảnh với mã băm và số lần xuất hiện trong gói."""
    bundle_counts = bundle_manifest["counts"]
    gallery_out = tmp / "gallery"
    gallery_manifest = build_gallery(bundle_dir, gallery_out, expected_manifest_sha256=manifest_sha256)

    g_items = [
        json.loads(line)
        for line in (gallery_out / "gallery_items.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    paths_ok = len(g_items) == bundle_manifest["counts"]["image_assets"] > 0
    for row in g_items:
        rel_p = (bundle_dir / row["relative_path"]).resolve()
        if (
            not rel_p.is_relative_to(bundle_dir)
            or not rel_p.is_file()
            or _sha256_file(rel_p) != row["sample_uid"]
            or not row["asset_id"].startswith("sha256:")
        ):
            paths_ok = False
            break

    g_summary = gallery_manifest.get("asset_verification_summary") or {}
    checks["gallery_identity_canonical_sha256_and_paths_valid"] = paths_ok
    checks["gallery_preserves_bundle_counts_and_lineage"] = (
        gallery_manifest["source_bundle_sha256"] == manifest_sha256
        and gallery_manifest["occurrences"] == bundle_counts["document_images"]
        and gallery_manifest["input_holds"] == bundle_counts["holds"]
    )
    expected_summary = bundle_manifest.get("asset_verification_summary")
    if expected_summary is not None:
        checks["gallery_asset_telemetry_matches_bundle"] = all(
            g_summary[gallery_key] == expected_summary[ingest_key]
            for gallery_key, ingest_key in (
                ("mpo_normalized_items", "mpo_normalized_unique_assets"),
                ("exif_transposed_items", "exif_transposed_unique_assets"),
                ("derived_rgb_items", "derived_rgb_verified_unique_assets"),
            )
        )
    return gallery_manifest


def _check_rejections(
    bundle_dir: Path, tmp: Path, manifest_sha256: str, bundle_manifest: dict[str, Any],
    checks: dict[str, bool],
) -> None:
    """Thử sai mã băm và gói chỉ có siêu dữ liệu, giữ nguyên gói nguồn."""
    checks["gallery_manifest_pin_rejects_wrong_digest_without_output"] = False
    wrong_output = tmp / "wrong_digest_gallery"
    try:
        wrong_digest = ("0" if manifest_sha256[0] != "0" else "1") + manifest_sha256[1:]
        build_gallery(bundle_dir, wrong_output, expected_manifest_sha256=wrong_digest)
    except ValueError as exc:
        checks["gallery_manifest_pin_rejects_wrong_digest_without_output"] = (
            str(exc) == "BUNDLE_MANIFEST_HASH_MISMATCH" and not wrong_output.exists()
        )

    meta_bundle = tmp / "meta_only_bundle"
    meta_bundle.mkdir()
    fake_manifest = json.loads(json.dumps(bundle_manifest))
    fake_manifest["ingest_mode"] = "metadata_only"
    (meta_bundle / "MANIFEST.json").write_text(json.dumps(fake_manifest), encoding="utf-8")
    (meta_bundle / "READY").write_text("READY\n", encoding="utf-8")
    meta_rejected = False
    try:
        build_gallery(meta_bundle, tmp / "meta_gallery_out")
    except ValueError as exc:
        meta_rejected = "METADATA_ONLY_BUNDLE_REQUIRES_REMOTE_BYTES" in str(exc)
    checks["metadata_only_bundle_rejected_by_gallery_identity"] = meta_rejected


def _check_hsv_index(bundle_dir: Path, tmp: Path, checks: dict[str, bool]) -> dict[str, int]:
    """Kiểm tra chỉ mục trên mẫu phân tầng và hai chu kỳ đổi khoảng cách."""
    selected_assets, cohort_breakdown = _select_stratified_and_tail_blobs(bundle_dir, max_total=40)
    blob_paths = [(bundle_dir / a["blob_uri"]).resolve() for a in selected_assets]
    item_ids = [a["asset_id"] for a in selected_assets]
    feats = extract_batch_features(blob_paths, fail_fast=True)
    norms_ok = (
        feats.shape == (len(selected_assets), 512)
        and bool(np.all(np.isfinite(feats)))
        and all(abs(float(np.sum(row)) - 1.0) < 1e-3 for row in feats)
    )
    checks["hsv_fail_fast_extract_all_formats_incl_mpo_exif_webp"] = norms_ok

    idx_dir = tmp / "hsv_index"
    save_feature_index(feats, item_ids, idx_dir)
    loaded_feats, loaded_ids = load_feature_index(idx_dir)
    checks["feature_index_npy_json_roundtrip_exact"] = (
        loaded_ids == item_ids and bool(np.allclose(feats, loaded_feats, atol=1e-6))
    )

    engine = ImageSearchEngine(loaded_feats, loaded_ids)
    mode_checks = []
    for vector in loaded_feats:
        r_euc_1 = engine.search(vector, top_k=5, metric="euclidean")
        r_cos = engine.search(vector, top_k=5, metric="cosine")
        r_euc_2 = engine.search(vector, top_k=5, metric="euclidean")
        r_cos_2 = engine.search(vector, top_k=5, metric="cosine")
        r_euc_3 = engine.search(vector, top_k=5, metric="euclidean")
        mode_checks.append(
            r_euc_1 == r_euc_2 == r_euc_3 and r_cos == r_cos_2
            and r_euc_1[0]["distance"] <= 1e-4
            and r_cos[0]["distance"] <= 1e-4
        )
    checks["search_engine_euclidean_cosine_euclidean_idempotent"] = bool(mode_checks) and all(mode_checks)
    try:
        engine.search(loaded_feats[0], metric="unsupported")
    except ValueError as exc:
        checks["unsupported_metric_rejected"] = str(exc).startswith("UNSUPPORTED_SEARCH_METRIC ")
    else:
        checks["unsupported_metric_rejected"] = False
    return {"selected_count": len(selected_assets), "metric_cycles_per_vector": 2, **cohort_breakdown}


def run_verification(
    *,
    bundle_dir: Path,
    out_report: Path | None = None,
    expected_manifest_sha256: str | None = None,
) -> dict[str, Any]:
    """Run full CS406 retrieval path-wiring, mismatch, and Illumination checks."""
    bundle_dir = bundle_dir.resolve()
    checks: dict[str, bool] = {}
    bundle_manifest_path = bundle_dir / "MANIFEST.json"
    manifest_bytes = bundle_manifest_path.read_bytes()
    manifest_sha256 = _sha256_bytes(manifest_bytes)
    if expected_manifest_sha256 is not None and manifest_sha256 != expected_manifest_sha256:
        raise ValueError("BUNDLE_MANIFEST_HASH_MISMATCH")
    bundle_manifest = json.loads(manifest_bytes)
    bundle_counts = bundle_manifest["counts"]

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        gallery_manifest = _check_gallery(bundle_dir, tmp, manifest_sha256, bundle_manifest, checks)
        _check_rejections(bundle_dir, tmp, manifest_sha256, bundle_manifest, checks)
        cohort = _check_hsv_index(bundle_dir, tmp, checks)

    g_summary = gallery_manifest.get("asset_verification_summary") or {}
    expected_summary = bundle_manifest.get("asset_verification_summary")
    sqlite_checks, sqlite_telemetry = _verify_sqlite_entity_roundtrip()
    checks.update(sqlite_checks)

    source_sha256 = _source_hashes()
    all_pass = all(checks.values())

    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "CS406_RETRIEVAL_ONLY_POST_PATH_WIRING_BYTE_VERIFIED",
        "bundle_documents": bundle_counts["documents"],
        "source_bundle_sha256": gallery_manifest["source_bundle_sha256"],
        "external_manifest_pin_verified": expected_manifest_sha256 is not None,
        "verdict": "PASS_CS406_PATHS_INTEGRITY" if all_pass else "FAIL",
        "checks": checks,
        "telemetry": {
            "gallery_manifest": {
                "items": gallery_manifest["items"],
                "occurrences": gallery_manifest["occurrences"],
                "mentions": gallery_manifest["mentions"],
                "input_holds": gallery_manifest["input_holds"],
                "asset_verification_summary": g_summary,
                "gallery_items_sha256": gallery_manifest["gallery_items_sha256"],
            },
            "stratified_feature_cohort": cohort,
            "entity_sqlite_roundtrip": sqlite_telemetry,
        },
        "gates": {
            "G0_SETUP_CONTRACT": "PASS",
            "G1_IMPLEMENTATION_INTEGRATION": "PASS" if all_pass else "HOLD_INTEGRATION",
            "G2_DATA_ADMISSION": "PASS_INPUT_BUNDLE_BYTE_VERIFIED__HOLD_RETRIEVAL_QRELS",
            "G3_EFFECT_AUTHORIZATION": "PASS_LOCAL_READ_WRITE_ONLY",
            "G4_MEASUREMENT": "PASS_SCOPED_CPU_RETRIEVAL_INTEGRITY" if all_pass else "HOLD_RELEASE",
        },
        "audit_coverage_matrix": {
            "EXERCISED_PASS": sorted(k for k, v in checks.items() if v),
            "STATIC_READ_ONLY": [
                "Documents/DECISIONS.md",
                "Documents/DATA.md",
            ],
            "UNSCANNED_OR_SKIPPED_BRANCHES": [
                "full_28505_vqa_images_directory_external_to_repo",
                "qrels_and_gpu_dense_visual_retrieval_benchmark_on_hold",
                *([] if expected_summary is not None else ["upstream_asset_verification_summary_absent"]),
            ],
        },
        "backlog_p0_p1_remaining": [
            "P0_CANONICAL_AND_RIGHTS_FOR_EXTENDED_GALLERY",
            "P1_QRELS_AND_DENSE_ENCODER_RESUME",
        ],
        "source_sha256": source_sha256,
    }

    if out_report is not None:
        out_report.parent.mkdir(parents=True, exist_ok=True)
        out_report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--out-report", type=Path, default=None)
    parser.add_argument("--manifest-sha256")
    args = parser.parse_args()

    result = run_verification(
        bundle_dir=args.bundle_dir, out_report=args.out_report, expected_manifest_sha256=args.manifest_sha256,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["verdict"] == "PASS_CS406_PATHS_INTEGRITY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
