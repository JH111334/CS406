"""Xếp hạng ảnh theo khoảng cách đặc trưng của CS406."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Optional

import numpy as np

SUPPORTED_METRICS = frozenset({"cosine", "euclidean"})


class ImageSearchEngine:
    """Cong cu truy van anh bang vector dac trung va ket noi metadata SQLite."""

    def __init__(
        self,
        features: np.ndarray,
        image_ids: list[str],
        db_path: Optional[Path] = None,
    ) -> None:
        arr = np.asarray(features, dtype=np.float32)
        if arr.ndim != 2:
            raise ValueError(f"Expected 2D feature matrix, got shape {arr.shape}")
        if arr.shape[0] != len(image_ids):
            raise ValueError(
                f"Feature count ({arr.shape[0]}) != image_ids length ({len(image_ids)})"
            )
        if not np.all(np.isfinite(arr)):
            raise ValueError("Feature matrix contains non-finite (NaN/Inf) values")
        if len(set(image_ids)) != len(image_ids) or any(not i for i in image_ids):
            raise ValueError("Mã ảnh thiếu hoặc trùng")
        self.features = arr
        self.image_ids = list(image_ids)
        self.db_path = Path(db_path) if db_path else None

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 5,
        metric: str = "euclidean",
    ) -> list[dict[str, Any]]:
        """Tim kiem Top-K anh tuong dong nhat voi vector truy van."""
        if metric not in SUPPORTED_METRICS:
            raise ValueError(f"UNSUPPORTED_SEARCH_METRIC {metric}")
        query = np.asarray(query_vector, dtype=np.float32).flatten()
        if not np.all(np.isfinite(query)):
            raise ValueError("Query vector contains non-finite (NaN/Inf) values")
        if self.features.shape[0] == 0 or top_k <= 0:
            return []
        if query.shape[0] != self.features.shape[1]:
            raise ValueError(
                f"Query dimension ({query.shape[0]}) != feature dimension ({self.features.shape[1]})"
            )

        if metric == "cosine":
            norm_q = np.linalg.norm(query)
            if not norm_q or not np.all(np.linalg.norm(self.features, axis=1)):
                raise ValueError("Cosine không xác định với vector không")
            q_norm = query / (norm_q + 1e-8) if norm_q > 0 else query
            feats_norm = np.linalg.norm(self.features, axis=1, keepdims=True)
            f_norm = self.features / (feats_norm + 1e-8)
            scores = np.dot(f_norm, q_norm)
            top_indices = np.argsort(-scores, kind="stable")[:top_k]
            distances = 1.0 - scores[top_indices]
        else:
            dists = np.linalg.norm(self.features - query, axis=1)
            top_indices = np.argsort(dists, kind="stable")[:top_k]
            distances = dists[top_indices]

        results = []
        for rank, idx in enumerate(top_indices):
            item_id = self.image_ids[idx]
            dist = float(distances[rank])
            score = float(max(0.0, 1.0 - dist))
            meta = self._lookup_metadata(item_id)
            results.append(
                {
                    "rank": rank + 1,
                    "item_id": item_id,
                    "distance": round(dist, 4),
                    "similarity_score": round(score, 4),
                    "metadata": meta,
                }
            )
        return results

    def _lookup_metadata(self, item_id: str) -> dict[str, Any]:
        """Tra cuu thong tin anh tu co so du lieu SQLite neu co."""
        if not self.db_path or not self.db_path.exists():
            return {"item_id": item_id}

        conn = sqlite3.connect(str(self.db_path))
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT item_id, category, entities_str, relative_path
                FROM general_info WHERE item_id = ?
                """,
                (item_id,),
            )
            row = cursor.fetchone()
        finally:
            conn.close()

        if row:
            return {
                "item_id": row[0],
                "category": row[1],
                "entities": [e.strip() for e in (row[2] or "").split(",") if e.strip()],
                "image_path": row[3],
            }
        return {"item_id": item_id}
