"""Tạo và kiểm tra chỉ mục màu từ thư mục ảnh do người dùng chọn."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath

import numpy as np

from .features.build_index import load_feature_index, save_feature_index
from .features.extract_histogram import extract_hsv_histogram
from .retrieval.search_engine import ImageSearchEngine
from .evidence.evidence_packager import package_retrieval_evidence


def digest(path: Path) -> str:
    """Định danh theo byte gốc."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _source(folder: Path, name: str) -> Path:
    """Chỉ chấp nhận đường dẫn tương đối nằm trong thư mục gốc sau khi giải liên kết."""
    if not isinstance(name, str) or not name or PureWindowsPath(name).anchor:
        raise ValueError("Đường dẫn ảnh không hợp lệ")
    relative = Path(name)
    if ".." in relative.parts or relative.as_posix() != name:
        raise ValueError("Đường dẫn ảnh chưa chuẩn hóa")
    path = (folder / relative).resolve()
    if not path.is_relative_to(folder) or not path.is_file():
        raise ValueError("Ảnh thiếu hoặc nằm ngoài kho")
    return path


def build(folder: Path, out: Path) -> None:
    """Giữ một đường dẫn tương đối cho mỗi mã băm."""
    folder = folder.resolve()
    files: dict[str, str] = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".mpo"}:
            name = path.relative_to(folder).as_posix()
            files.setdefault(digest(_source(folder, name)), name)
    if len(files) < 2:
        raise ValueError("Cần ít nhất hai ảnh khác nhau")
    matrix = np.stack([extract_hsv_histogram(folder / name) for name in files.values()])
    features, ids = save_feature_index(matrix, list(files), out)
    record = {"schema": "cs406-hsv-l1-v1", "files": files,
              "features": digest(features), "ids": digest(ids)}
    (out / "manifest.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf8")


def load(folder: Path, out: Path) -> tuple[ImageSearchEngine, dict[str, str]]:
    """Từ chối chỉ mục sai phiên bản, thứ tự, kích thước hoặc nội dung."""
    record = json.loads((out / "manifest.json").read_bytes())
    if not isinstance(record, dict) or not isinstance(record.get("files"), dict):
        raise ValueError("Sai cấu trúc danh mục ảnh")
    if (record.get("schema") != "cs406-hsv-l1-v1" or digest(out / "features.npy") != record.get("features")
            or digest(out / "ids.json") != record.get("ids")):
        raise ValueError("Chỉ mục đã thay đổi")
    matrix, ids = load_feature_index(out)
    files = record["files"]
    if (not isinstance(matrix, np.ndarray) or matrix.dtype != np.float32
            or not np.isfinite(matrix).all() or ids != list(files) or len(ids) < 2 or matrix.shape != (len(ids), 512)
            or np.any(matrix < 0) or not np.allclose(matrix.sum(axis=1), 1)):
        raise ValueError("Sai liên kết ảnh và đặc trưng")
    folder = folder.resolve()
    for key, name in files.items():
        if digest(_source(folder, name)) != key:
            raise ValueError("Ảnh nguồn đã thay đổi")
    return ImageSearchEngine(matrix, ids), files


def retrieve(engine: ImageSearchEngine, files: dict[str, str], key: str,
             metric: str, k: int) -> dict:
    """Loại ảnh truy vấn trước khi đánh lại thứ hạng."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("K phải là số nguyên dương")
    query = engine.features[engine.image_ids.index(key)]
    hits = [h for h in engine.search(query, k + 1, metric) if h["item_id"] != key][:k]
    for rank, hit in enumerate(hits, 1):
        hit["rank"] = rank
        hit["metadata"] = {"image_path": files[hit["item_id"]]}
    packet = package_retrieval_evidence(key, "", hits, k)
    packet["metric"] = metric
    return packet


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    build(args.folder, args.out)
    load(args.folder, args.out)
