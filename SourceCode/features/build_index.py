"""Đọc và ghi chỉ mục đặc trưng với thứ tự mã ảnh cố định."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

import numpy as np


def validate_index(features: np.ndarray, image_ids: Sequence[str]) -> np.ndarray:
    """Kiểm tra liên kết một hàng với một mã ảnh trước khi ghi hoặc tìm kiếm."""
    arr = np.asarray(features)
    if arr.ndim != 2 or arr.shape[1] == 0 or arr.dtype.kind not in "iuf":
        raise ValueError("Đặc trưng phải là ma trận số thực có ít nhất một cột")
    if isinstance(image_ids, (str, bytes)) or len(image_ids) != arr.shape[0]:
        raise ValueError("Số mã ảnh khác số hàng của ma trận")
    if any(not isinstance(key, str) or not key.strip() for key in image_ids):
        raise ValueError("Mã ảnh phải là chuỗi có nội dung")
    if len(set(image_ids)) != len(image_ids):
        raise ValueError("Mã ảnh trùng")
    with np.errstate(over="ignore"):
        matrix = arr.astype(np.float32, copy=False)
    if not np.isfinite(matrix).all():
        raise ValueError("Đặc trưng ngoài miền hữu hạn của float32")
    return matrix


def save_feature_index(
    features: np.ndarray,
    image_ids: Sequence[str],
    output_dir: Path,
) -> tuple[Path, Path]:
    """Ghi ma trận float32 và dãy mã ảnh theo đúng thứ tự hàng."""
    matrix = validate_index(features, image_ids)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    feat_path = output_dir / "features.npy"
    ids_path = output_dir / "ids.json"

    np.save(str(feat_path), matrix, allow_pickle=False)
    with open(ids_path, "w", encoding="utf-8") as f:
        json.dump(list(image_ids), f, ensure_ascii=False, indent=2)

    return feat_path, ids_path


def load_feature_index(
    index_dir: Path,
) -> tuple[np.ndarray, list[str]]:
    """Đọc lại cặp tệp và kiểm tra từng mã ảnh trước khi trả về."""
    index_dir = Path(index_dir)
    feat_path = index_dir / "features.npy"
    ids_path = index_dir / "ids.json"

    if not feat_path.exists() or not ids_path.exists():
        raise FileNotFoundError(f"Không tìm thấy chỉ mục tại {index_dir}")

    features = np.load(str(feat_path), allow_pickle=False)
    with open(ids_path, "r", encoding="utf-8") as f:
        image_ids = json.load(f)

    if not isinstance(features, np.ndarray) or features.dtype != np.float32:
        raise ValueError("Tệp chỉ mục phải chứa một ma trận float32")
    if not isinstance(image_ids, list):
        raise ValueError("ids.json phải chứa danh sách mã ảnh")
    return validate_index(features, image_ids), image_ids
