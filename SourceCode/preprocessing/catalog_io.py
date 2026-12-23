"""Bảy bảng của danh mục ảnh, thứ tự ghi và dấu kiểm toàn vẹn."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, fields
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, BinaryIO, TypedDict

Row = dict[str, Any]


class TableDigest(TypedDict):
    path: str
    rows: int
    bytes: int
    sha256: str


def stable_id(prefix: str, *parts: str) -> str:
    """Giữ nguyên cách mã hóa khóa ở cả hai phiên bản danh mục."""
    payload = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return prefix + hashlib.sha256(payload).hexdigest()[:32]


def read_jsonl(path: Path) -> list[Row]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


@contextmanager
def _atomic_output(path: Path) -> Iterator[BinaryIO]:
    """Giữ nguyên tệp cũ nếu việc ghi bản thay thế bị ngắt."""
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(stream.name)
    try:
        with stream:
            yield stream
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _write_table(path: Path, rows: list[Row]) -> TableDigest:
    """Băm trên chính luồng byte ghi ra, không tạo bản sao toàn bảng trong RAM."""
    digest = hashlib.sha256()
    with _atomic_output(path) as stream:
        for row in rows:
            raw = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
            digest.update(raw)
            stream.write(raw)
        size = stream.tell()
    return {"path": path.name, "rows": len(rows), "bytes": size, "sha256": digest.hexdigest()}


@dataclass(slots=True)
class CatalogTables:
    """Mỗi trường tương ứng đúng một tệp JSONL trong manifest."""

    entities: list[Row] = field(default_factory=list)
    image_assets: list[Row] = field(default_factory=list)
    gallery_items: list[Row] = field(default_factory=list)
    item_entity_links: list[Row] = field(default_factory=list)
    general_info_table: list[Row] = field(default_factory=list)
    embedding_inputs: list[Row] = field(default_factory=list)
    audit_queue: list[Row] = field(default_factory=list)

    @classmethod
    def read(cls, folder: Path) -> CatalogTables:
        return cls(**{f.name: read_jsonl(folder / f"{f.name}.jsonl") for f in fields(cls)})

    def top_entities(self) -> list[Row]:
        keys = ("entity_id", "canonical_name", "entity_type", "unique_asset_count")
        return [{key: row[key] for key in keys} for row in self.entities[:20]]

    def publish(self, folder: Path, summary: Row) -> None:
        """Chỉ đánh dấu READY sau khi đã ghi xong cả bảy bảng và manifest."""
        folder.mkdir(parents=True, exist_ok=True)
        ready = folder / "READY"
        ready.unlink(missing_ok=True)
        files = {
            f"{f.name}.jsonl": _write_table(folder / f"{f.name}.jsonl", getattr(self, f.name))
            for f in fields(self)
        }
        # v1 có LF ở cuối SUMMARY và xuống dòng theo hệ điều hành trong MANIFEST.
        v1 = summary["schema_version"] == "cs406-entity-catalog-v1"
        encoded = json.dumps(summary, ensure_ascii=False, indent=2)
        payload = (encoded + ("\n" if v1 else "")).encode("utf-8")
        with _atomic_output(folder / "SUMMARY.json") as stream:
            stream.write(payload)
        manifest = {
            "schema_version": summary["schema_version"],
            "gallery_id": summary["gallery_id"],
            "dataset_revision": summary["dataset_revision"],
            "files": files,
            "summary_sha256": hashlib.sha256(payload).hexdigest(),
        }
        raw = json.dumps(manifest, ensure_ascii=False, indent=2)
        if v1:
            raw = (raw + "\n").replace("\n", os.linesep)
        with _atomic_output(folder / "MANIFEST.json") as stream:
            stream.write(raw.encode("utf-8"))
        ready.write_text("READY\n", encoding="utf-8")
