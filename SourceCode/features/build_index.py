"""Luu tru ma tran dac trung va lap chi muc tim kiem.

Dong goi ma tran dac trung 512 chieu vao tep npy va danh sach ID anh vao json
de ho tro cong cu tim kiem nap vao RAM khi truy van.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

import numpy as np


def save_feature_index(
    features: np.ndarray,
    image_ids: Sequence[str],
    output_dir: Path,
) -> tuple[Path, Path]:
    """Luu ma tran dac trung va danh sach ID ra file."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    feat_path = output_dir / "features.npy"
    ids_path = output_dir / "ids.json"

    np.save(str(feat_path), features.astype(np.float32))
    with open(ids_path, "w", encoding="utf-8") as f:
        json.dump(list(image_ids), f, ensure_ascii=False, indent=2)

    return feat_path, ids_path


def load_feature_index(
    index_dir: Path,
) -> tuple[np.ndarray, list[str]]:
    """Nap ma tran dac trung va danh sach ID tu thu muc chi muc."""
    index_dir = Path(index_dir)
    feat_path = index_dir / "features.npy"
    ids_path = index_dir / "ids.json"

    if not feat_path.exists() or not ids_path.exists():
        raise FileNotFoundError(f"Khong tim thay chi muc tai {index_dir}")

    features = np.load(str(feat_path))
    with open(ids_path, "r", encoding="utf-8") as f:
        image_ids = json.load(f)

    return features, image_ids
