"""Xay dung database metadata SQLite tu cac bang JSONL thuc the van hoa.

Doc cac file JSONL tu artifacts/entity_catalog_v2 va tao database
metadata.db voi cac chi muc ho tro truy van nhanh online.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def build_metadata_database(
    catalog_dir: Path,
    output_db_path: Path,
) -> Path:
    """Bien dich cac bang JSONL vao co so du lieu SQLite."""
    catalog_dir = Path(catalog_dir)
    output_db_path = Path(output_db_path)
    output_db_path.parent.mkdir(parents=True, exist_ok=True)

    if output_db_path.exists():
        output_db_path.unlink()

    conn = sqlite3.connect(str(output_db_path))
    cursor = conn.cursor()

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

    # 1. Nap image_assets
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

    # 2. Nap entities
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

    # 3. Nap gallery_items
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

    # 4. Nap item_entity_links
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

    # 5. Nap general_info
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

    # Tao cac chi muc (Indices)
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


if __name__ == "__main__":
    import sys

    base_dir = Path(__file__).resolve().parents[3]
    cat_dir = base_dir / "artifacts" / "entity_catalog_v2"
    out_path = base_dir / "Documents" / "DELIVER" / "database" / "metadata.db"
    if len(sys.argv) > 1:
        cat_dir = Path(sys.argv[1])
    if len(sys.argv) > 2:
        out_path = Path(sys.argv[2])

    print(f"Building SQLite metadata from {cat_dir} -> {out_path}...")
    res = build_metadata_database(cat_dir, out_path)
    print(f"Metadata database successfully created at {res} ({res.stat().st_size / (1024*1024):.2f} MB)")
