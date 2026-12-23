"""Xếp hạng ảnh theo khoảng cách đặc trưng của CS406."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Optional

import numpy as np

from ..features.build_index import validate_index

SUPPORTED_METRICS = frozenset({"cosine", "euclidean"})


class ImageSearchEngine:
    """Xếp hạng vector ảnh và ghép metadata theo khóa SQLite."""

    def __init__(
        self,
        features: np.ndarray,
        image_ids: list[str],
        db_path: Optional[Path] = None,
    ) -> None:
        """Cố định ma trận độc lập với vùng nhớ đầu vào để giữ nguyên thứ hạng."""
        self.features = validate_index(features, image_ids).copy()
        self.image_ids = list(image_ids)
        self.db_path = Path(db_path) if db_path else None

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 5,
        metric: str = "euclidean",
    ) -> list[dict[str, Any]]:
        """Giữ thứ tự chỉ mục khi nhiều ảnh có cùng khoảng cách."""
        if metric not in SUPPORTED_METRICS:
            raise ValueError(f"UNSUPPORTED_SEARCH_METRIC {metric}")
        if isinstance(top_k, (bool, np.bool_)) or not isinstance(top_k, (int, np.integer)):
            raise ValueError("K phải là số nguyên")
        raw = np.asarray(query_vector)
        if raw.dtype.kind not in "iuf":
            raise ValueError("Vector truy vấn phải chứa số thực")
        with np.errstate(over="ignore"):
            query = raw.astype(np.float32).ravel().astype(np.float64)
        if not np.all(np.isfinite(query)):
            raise ValueError("Query vector contains non-finite (NaN/Inf) values")
        if self.features.shape[0] == 0 or top_k <= 0:
            return []
        if query.shape[0] != self.features.shape[1]:
            raise ValueError(
                f"Query dimension ({query.shape[0]}) != feature dimension ({self.features.shape[1]})"
            )

        # Bình phương float32 có thể tràn hoặc về 0 ngay cả khi đầu vào hữu hạn.
        matrix = self.features.astype(np.float64)
        if metric == "cosine":
            norm_q = np.linalg.norm(query)
            norms = np.linalg.norm(matrix, axis=1)
            if not norm_q or not np.all(norms):
                raise ValueError("Cosine không xác định với vector không")
            scores = (matrix @ (query / norm_q)) / norms
            dists = 1.0 - np.clip(scores, -1.0, 1.0)
        else:
            dists = np.linalg.norm(matrix - query, axis=1)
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
        """Chỉ lấy metadata hiển thị, loại các trường hỏi đáp khỏi kết quả."""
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
