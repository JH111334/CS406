"""Tạo cơ sở dữ liệu SQLite từ catalog thực thể văn hóa JSONL."""


from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)


def _create_schema(cursor: sqlite3.Cursor) -> None:
    """Dùng cùng lược đồ cho mọi tập con của catalog."""
    cursor.execute("PRAGMA synchronous = OFF;")
    cursor.execute("PRAGMA journal_mode = MEMORY;")
    cursor.execute("PRAGMA temp_store = MEMORY;")

    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS image_assets (
            asset_id TEXT PRIMARY KEY,
            sha256 TEXT UNIQUE NOT NULL,
            blob_uri TEXT NOT NULL,
            mime_type TEXT NOT NULL,
            width INTEGER NOT NULL,
            height INTEGER NOT NULL,
            file_size INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS entities (
            entity_id TEXT PRIMARY KEY,
            canonical_name TEXT NOT NULL,
            category TEXT NOT NULL,
            confidence REAL NOT NULL,
            aliases TEXT NOT NULL,
            occurrences INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS gallery_items (
            item_id TEXT PRIMARY KEY,
            asset_id TEXT NOT NULL,
            sample_uid TEXT NOT NULL,
            relative_path TEXT NOT NULL,
            source_split TEXT NOT NULL,
            category TEXT,
            is_searchable INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (asset_id) REFERENCES image_assets(asset_id)
        );

        CREATE TABLE IF NOT EXISTS item_entity_links (
            item_id TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            confidence REAL NOT NULL,
            source TEXT NOT NULL,
            match_type TEXT NOT NULL,
            PRIMARY KEY (item_id, entity_id, source),
            FOREIGN KEY (item_id) REFERENCES gallery_items(item_id),
            FOREIGN KEY (entity_id) REFERENCES entities(entity_id)
        );

        CREATE TABLE IF NOT EXISTS general_info (
            item_id TEXT PRIMARY KEY,
            asset_id TEXT NOT NULL,
            category TEXT,
            q1 TEXT,
            a1 TEXT,
            q2 TEXT,
            a2 TEXT,
            entities_str TEXT,
            tags_str TEXT,
            relative_path TEXT,
            FOREIGN KEY (item_id) REFERENCES gallery_items(item_id)
        );
        """
    )


def _load_image_assets(catalog_dir: Path, cursor: sqlite3.Cursor) -> None:
    """Nạp bảng image_assets nếu có tệp nguồn."""
    assets_file = catalog_dir / "image_assets.jsonl"
    if assets_file.exists():
        rows = []
        with open(assets_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                file_sz = d.get("file_size") if d.get("file_size") is not None else d.get("byte_size", 0)
                rows.append((
                    d.get("asset_id", ""),
                    d.get("sha256", ""),
                    d.get("blob_uri") or d.get("canonical_blob_uri") or "",
                    d.get("mime_type", "image/jpeg"),
                    int(d.get("width") or 0),
                    int(d.get("height") or 0),
                    int(file_sz or 0),
                ))
        cursor.executemany(
            "INSERT OR REPLACE INTO image_assets VALUES (?, ?, ?, ?, ?, ?, ?);",
            rows,
        )


def _load_entities(catalog_dir: Path, cursor: sqlite3.Cursor) -> None:
    """Nạp bảng entities nếu có tệp nguồn."""
    entities_file = catalog_dir / "entities.jsonl"
    if entities_file.exists():
        rows = []
        with open(entities_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                aliases = d.get("aliases", [])
                aliases_str = json.dumps(aliases, ensure_ascii=False) if isinstance(aliases, list) else str(aliases)
                occ_val = d.get("occurrences")
                if occ_val is None:
                    occ_val = d.get("occurrence_count") if d.get("occurrence_count") is not None else d.get("unique_asset_count", 1)
                rows.append((
                    d.get("entity_id", ""),
                    d.get("canonical_name", ""),
                    d.get("category") or d.get("primary_category") or d.get("entity_type") or "Uncategorized",
                    float(d.get("confidence", 1.0)),
                    aliases_str,
                    int(occ_val or 1),
                ))
        cursor.executemany(
            "INSERT OR REPLACE INTO entities VALUES (?, ?, ?, ?, ?, ?);",
            rows,
        )


def _load_gallery_items(catalog_dir: Path, cursor: sqlite3.Cursor) -> None:
    """Nạp bảng gallery_items nếu có tệp nguồn."""
    items_file = catalog_dir / "gallery_items.jsonl"
    if items_file.exists():
        rows = []
        with open(items_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                sample_uids = d.get("source_sample_uids") or []
                img_keys = d.get("source_image_keys") or []
                rows.append((
                    d.get("item_id", ""),
                    d.get("asset_id", ""),
                    d.get("sample_uid") or (sample_uids[0] if sample_uids else ""),
                    d.get("relative_path") or (img_keys[0] if img_keys else ""),
                    d.get("source_split") or d.get("safe_group_split") or "train",
                    d.get("category", ""),
                    1 if d.get("is_searchable", True) else 0,
                ))
        cursor.executemany(
            "INSERT OR REPLACE INTO gallery_items VALUES (?, ?, ?, ?, ?, ?, ?);",
            rows,
        )


def _load_item_entity_links(catalog_dir: Path, cursor: sqlite3.Cursor) -> None:
    """Nạp bảng item_entity_links nếu có tệp nguồn."""
    links_file = catalog_dir / "item_entity_links.jsonl"
    if links_file.exists():
        rows = []
        with open(links_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                rows.append((
                    d.get("item_id", ""),
                    d.get("entity_id", ""),
                    float(d.get("confidence", 1.0)),
                    d.get("source") or d.get("source_field") or "unknown",
                    d.get("match_type") or d.get("role") or "exact",
                ))
        cursor.executemany(
            "INSERT OR REPLACE INTO item_entity_links VALUES (?, ?, ?, ?, ?);",
            rows,
        )


def _load_general_info(catalog_dir: Path, cursor: sqlite3.Cursor) -> None:
    """Nạp bảng general_info nếu có tệp nguồn."""
    info_file = catalog_dir / "general_info_table.jsonl"
    if info_file.exists():
        rows = []
        with open(info_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                ents = d.get("entities")
                if not ents and d.get("primary_entity_name"):
                    ents = [d["primary_entity_name"]]
                ents = ents or []
                ents_str = ", ".join(str(x) for x in ents) if isinstance(ents, list) else str(ents)
                tags = d.get("tags", [])
                tags_str = ", ".join(str(x) for x in tags) if isinstance(tags, list) else str(tags)
                img_keys = d.get("source_image_keys") or []
                rows.append((
                    d.get("item_id", ""),
                    d.get("asset_id", ""),
                    d.get("category", ""),
                    d.get("q1") or d.get("q1_question") or "",
                    d.get("a1") or d.get("q1_answer") or "",
                    d.get("q2") or d.get("q2_question") or "",
                    d.get("a2") or d.get("q2_answer") or "",
                    ents_str,
                    tags_str,
                    d.get("relative_path") or (img_keys[0] if img_keys else ""),
                ))
        cursor.executemany(
            "INSERT OR REPLACE INTO general_info VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
            rows,
        )


def build_metadata_database(
    catalog_dir: Path,
    output_db_path: Path,
) -> Path:
    """Tạo mới cơ sở dữ liệu và chỉ mục cho từng bảng nguồn."""
    catalog_dir = Path(catalog_dir)
    output_db_path = Path(output_db_path)
    output_db_path.parent.mkdir(parents=True, exist_ok=True)

    if output_db_path.exists():
        output_db_path.unlink()

    conn = sqlite3.connect(str(output_db_path))
    cursor = conn.cursor()

    _create_schema(cursor)
    _load_image_assets(catalog_dir, cursor)
    _load_entities(catalog_dir, cursor)
    _load_gallery_items(catalog_dir, cursor)
    _load_item_entity_links(catalog_dir, cursor)
    _load_general_info(catalog_dir, cursor)

    cursor.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_assets_sha256 ON image_assets(sha256);
        CREATE INDEX IF NOT EXISTS idx_items_asset ON gallery_items(asset_id);
        CREATE INDEX IF NOT EXISTS idx_items_category ON gallery_items(category);
        CREATE INDEX IF NOT EXISTS idx_links_item ON item_entity_links(item_id);
        CREATE INDEX IF NOT EXISTS idx_links_entity ON item_entity_links(entity_id);
        CREATE INDEX IF NOT EXISTS idx_entities_category ON entities(category);
        CREATE INDEX IF NOT EXISTS idx_general_category ON general_info(category);
        """
    )

    conn.commit()
    conn.close()
    return output_db_path


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Tạo SQLite từ catalog CS406 đã xuất.")
    parser.add_argument("catalog", type=Path, help="Thư mục catalog JSONL")
    parser.add_argument("output", type=Path, help="Đường dẫn SQLite đầu ra")
    args = parser.parse_args()
    if not (args.catalog / "MANIFEST.json").is_file() or not (args.catalog / "READY").is_file():
        parser.error("Catalog phải có MANIFEST.json và READY")
    print(build_metadata_database(args.catalog, args.output))


if __name__ == "__main__":
    main()
