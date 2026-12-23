
"""Gán ID gallery và trích entity ứng viên từ dữ liệu nguồn."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _stable(prefix: str, *parts: str) -> str:
    data = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()
    return prefix + _digest(data)[:32]


def _scoped(root: Path, name: str) -> Path:
    path = (root / name).resolve()
    if Path(name).is_absolute() or not path.is_relative_to(root.resolve()):
        raise ValueError(f"PATH_OUTSIDE_BUNDLE {name}")
    return path


def _rows(root: Path, manifest: dict[str, Any], name: str) -> list[dict[str, Any]]:
    count = manifest["counts"][name]
    filename = name + ".jsonl"
    info = manifest["files"].get(filename)
    if info is None:
        if count != 0:
            raise ValueError(f"MISSING_BUNDLE_FILE {filename}")
        return []
    data = _scoped(root, filename).read_bytes()
    if _digest(data) != info["sha256"] or len(data) != info["bytes"]:
        raise ValueError(f"BUNDLE_HASH_MISMATCH {filename}")
    rows = [json.loads(line) for line in data.splitlines() if line.strip()]
    if len(rows) != count:
        raise ValueError(f"BUNDLE_COUNT_MISMATCH {filename}")
    return rows


def _alias_key(text: str) -> str:
    return unicodedata.normalize("NFC", text.strip()).casefold()


def _lexicon(data: bytes | None) -> tuple[dict[str, Any], ...]:
    if data is None:
        return ()
    entries = json.loads(data)
    if not isinstance(entries, list):
        raise ValueError("INVALID_ENTITY_LEXICON")
    seen: dict[str, str] = {}
    identities = set()
    for entry in entries:
        entity_id, label, aliases = entry["entity_id"], entry["label"], entry["aliases"]
        if not isinstance(entity_id, str) or not entity_id.strip() or entity_id in identities:
            raise ValueError("DUPLICATE_OR_INVALID_ENTITY_ID")
        if not isinstance(label, str) or not label.strip() or not isinstance(aliases, list):
            raise ValueError("INVALID_ENTITY_LEXICON")
        identities.add(entity_id)
        for alias in [label, *aliases]:
            if not isinstance(alias, str) or not alias.strip():
                raise ValueError("INVALID_ENTITY_ALIAS")
            key = _alias_key(alias)
            if key in seen and seen[key] != entity_id:
                raise ValueError(f"AMBIGUOUS_ENTITY_ALIAS {alias}")
            seen[key] = entity_id
    return tuple(entries)


def _caption_mentions(text: str, lexicon: tuple[dict[str, Any], ...]) -> list[dict[str, Any]]:
    result = {}
    for entry in lexicon:
        for alias in [entry["label"], *entry["aliases"]]:
            alias = unicodedata.normalize("NFC", alias.strip())
            for match in re.finditer(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", text, re.IGNORECASE):
                key = (entry["entity_id"], match.start(), match.end())
                result[key] = {
                    "entity_id": entry["entity_id"], "label": entry["label"], "quote": match[0],
                    "start": match.start(), "end": match.end(), "field": "caption",
                    "role": "CAPTION_MENTION", "status": "CANDIDATE",
                }
    return sorted(result.values(), key=lambda row: (row["start"], row["end"], row["entity_id"]))


def _unique(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    result = {row[key]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f"DUPLICATE_SOURCE_KEY {key}")
    return result


def _read_manifest(bundle: Path, expected_manifest_sha256: str | None) -> tuple[dict[str, Any], str, str]:
    """Chỉ nhận bundle đã xác minh byte nguồn."""
    if not (bundle / "READY").is_file() or (bundle / "FAILED").exists():
        raise ValueError("BUNDLE_NOT_READY")
    manifest_bytes = _scoped(bundle, "MANIFEST.json").read_bytes()
    manifest_sha256 = _digest(manifest_bytes)
    if expected_manifest_sha256 is not None and manifest_sha256 != expected_manifest_sha256:
        raise ValueError("BUNDLE_MANIFEST_HASH_MISMATCH")
    manifest = json.loads(manifest_bytes)
    if manifest["schema_version"] != "semeval-v2.2":
        raise ValueError("SOURCE_SCHEMA_MISMATCH")
    if manifest.get("ingest_mode", "byte_verified") != "byte_verified":
        raise ValueError("METADATA_ONLY_BUNDLE_REQUIRES_REMOTE_BYTES")
    source_sha = manifest["input_sha256"]
    if not re.fullmatch(r"[0-9a-f]{64}", source_sha):
        raise ValueError("INVALID_CANONICAL_SHA")
    return manifest, manifest_sha256, source_sha


def _collect_origins(
    occurrences: dict[str, dict[str, Any]], documents: dict[str, dict[str, Any]],
    assets: dict[str, dict[str, Any]], subject_ids: dict[str, str], lexicon: tuple[dict[str, Any], ...],
) -> dict[str, list[dict[str, Any]]]:
    """Giữ nguồn gốc từng lần xuất hiện ngay cả khi ảnh trùng byte."""
    origin_by_asset: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for occurrence in occurrences.values():
        asset_id = occurrence["asset_id"]
        document = documents[occurrence["doc_id"]]
        if asset_id not in assets:
            raise ValueError("OCCURRENCE_ASSET_NOT_FOUND")
        if not occurrence.get("source_block_id") or not occurrence.get("section_key"):
            raise ValueError("OCCURRENCE_PROVENANCE_MISSING")
        caption = unicodedata.normalize("NFC", occurrence.get("caption") or "")
        title = unicodedata.normalize("NFC", document["title"])
        source = document["source_key"]
        if urlsplit(source).scheme not in {"https", "http"} or not urlsplit(source).hostname:
            raise ValueError("INVALID_ARTICLE_SOURCE")
        if not title.strip() or not document["source_revision"]:
            raise ValueError("ARTICLE_PROVENANCE_MISSING")
        entity = {
            "entity_id": subject_ids.get(_alias_key(title)) or _stable("ent_", "article", source),
            "label": title, "quote": title,
            "start": 0, "end": len(title), "field": "title",
            "role": "ARTICLE_SUBJECT", "status": "CANDIDATE",
        }
        origin_by_asset[asset_id].append({
            **occurrence["metadata"],
            "occurrence_id": occurrence["occurrence_id"], "doc_id": document["doc_id"],
            "source_key": source, "source_revision": document["source_revision"],
            "canonical_uri": document["metadata"]["canonical_uri"],
            "section_key": occurrence["section_key"], "source_block_id": occurrence["source_block_id"],
            "source_title_nfc": title, "source_caption_nfc": caption,
            "entity_mentions": [entity, *_caption_mentions(caption, lexicon)],
        })
    return origin_by_asset


def _gallery_items(
    bundle: Path, gallery_id: str, assets: dict[str, dict[str, Any]],
    origin_by_asset: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """Gộp ảnh sau khi đối chiếu SHA-256 và mã tài sản."""
    items: dict[str, dict[str, Any]] = {}
    for asset_id, origins in sorted(origin_by_asset.items()):
        asset = assets[asset_id]
        data = _scoped(bundle, asset["blob_uri"]).read_bytes()
        sha = _digest(data)
        if sha != asset["sha256"] or asset_id not in {f"sha256:{sha}", f"a_{sha}"}:
            raise ValueError("GALLERY_ASSET_HASH_MISMATCH")
        item_id = _stable("g_", gallery_id, asset_id)
        items[item_id] = {
            "item_id": item_id, "gallery_id": gallery_id, "asset_id": asset_id,
            "sample_uid": sha, "relative_path": asset["blob_uri"], "source_split": "external",
            "category": None, "is_searchable": False,
            "metadata": {
                "projection": "unique-asset-v2",
                "source_occurrences": sorted(origins, key=lambda row: row["occurrence_id"]),
            },
        }
    return items


def _normalization_counts(items: dict[str, dict[str, Any]]) -> tuple[int, int, int]:
    """Mỗi ảnh chỉ đóng góp một lần cho mỗi phép chuẩn hóa."""
    mpo_items = 0
    exif_items = 0
    derived_items = 0
    for row in items.values():
        occs = row["metadata"]["source_occurrences"]
        if any((o.get("source_media") or {}).get("mpo_normalized") for o in occs):
            mpo_items += 1
        if any((o.get("source_media") or {}).get("exif_transposed") for o in occs):
            exif_items += 1
        if any((o.get("normalized_derivative") or {}).get("verified") for o in occs):
            derived_items += 1
    return mpo_items, exif_items, derived_items


def build_gallery(
    bundle: Path, output: Path, lexicon_path: Path | None = None, *, expected_manifest_sha256: str | None = None
) -> dict[str, Any]:
    """Gộp ảnh theo SHA-256 và giữ tất cả lần xuất hiện."""
    manifest, manifest_sha256, source_sha = _read_manifest(bundle, expected_manifest_sha256)
    gallery_id = "crawl_" + _digest((source_sha + "unique-asset-v2").encode())[:24]
    documents = _unique(_rows(bundle, manifest, "documents"), "doc_id")
    assets = _unique(_rows(bundle, manifest, "image_assets"), "asset_id")
    occurrences = _unique(_rows(bundle, manifest, "document_images"), "occurrence_id")
    lexicon_bytes = lexicon_path.read_bytes() if lexicon_path else None
    lexicon = _lexicon(lexicon_bytes)
    subject_ids = {
        _alias_key(alias): entry["entity_id"]
        for entry in lexicon for alias in [entry["label"], *entry["aliases"]]
    }
    origin_by_asset = _collect_origins(occurrences, documents, assets, subject_ids, lexicon)
    items = _gallery_items(bundle, gallery_id, assets, origin_by_asset)
    output.mkdir(parents=True, exist_ok=False)
    try:
        payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in items.values())
        (output / "gallery_items.jsonl").write_bytes(payload.encode())
        mpo_items, exif_items, derived_items = _normalization_counts(items)
        result = {
            "gallery_id": gallery_id, "status": "draft", "schema_version": "cs406-v1.2",
            "source_bundle_sha256": manifest_sha256, "source_canonical_sha256": source_sha,
            "lexicon_sha256": _digest(lexicon_bytes) if lexicon_bytes is not None else None,
            "input_holds": manifest["counts"]["holds"], "items": len(items),
            "occurrences": len(occurrences),
            "mentions": sum(len(o["entity_mentions"]) for rows in origin_by_asset.values() for o in rows),
            "asset_verification_summary": {
                "mpo_normalized_items": mpo_items,
                "exif_transposed_items": exif_items,
                "derived_rgb_items": derived_items,
            },
            "gallery_items_sha256": _digest(payload.encode()),
        }
        (output / "MANIFEST.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
        (output / "READY").write_text("Draft gallery items complete.\n", encoding="utf8")
        return result
    except Exception:
        (output / "FAILED").write_text("Use a fresh output directory.\n", encoding="utf8")
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--lexicon", type=Path)
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = build_gallery(args.bundle, args.out, args.lexicon, expected_manifest_sha256=args.manifest_sha256)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
