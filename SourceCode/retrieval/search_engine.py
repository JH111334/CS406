"""Cong cu tim kiem anh theo khoang cach dac trung va tra cuu metadata.

Tinh toan khoang cach Euclid hoac do tuong dong Cosine giua vector truy van
va ma tran chi muc, xap hang lay Top-K anh phu hop nhat.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Optional

import numpy as np


class ImageSearchEngine:
    """Cong cu truy van anh bang vector dac trung va ket noi metadata SQLite."""

    def __init__(
        self,
        features: np.ndarray,
        image_ids: list[str],
        db_path: Optional[Path] = None,
    ) -> None:
        self.features = features.astype(np.float32)
        self.image_ids = list(image_ids)
        self.db_path = Path(db_path) if db_path else None

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 5,
        metric: str = "euclidean",
    ) -> list[dict[str, Any]]:
        """Tim kiem Top-K anh tuong dong nhat voi vector truy van."""
        if metric not in {"cosine", "euclidean"}:
            raise ValueError(f"UNSUPPORTED_SEARCH_METRIC {metric}")
        query = query_vector.astype(np.float32).flatten()

        if metric == "cosine":
            # Chuan hoa L2 roi tinh tich vo huong
            norm_q = np.linalg.norm(query)
            q_norm = query / (norm_q + 1e-8) if norm_q > 0 else query

            feats_norm = np.linalg.norm(self.features, axis=1, keepdims=True)
            f_norm = self.features / (feats_norm + 1e-8)

            scores = np.dot(f_norm, q_norm)
            top_indices = np.argsort(scores)[::-1][:top_k]
            distances = 1.0 - scores[top_indices]
        else:
            # Khoang cach Euclid mac dinh
            dists = np.linalg.norm(self.features - query, axis=1)
            top_indices = np.argsort(dists)[:top_k]
            distances = dists[top_indices]

        results = []
        for rank, idx in enumerate(top_indices):
            item_id = self.image_ids[idx]
            dist = float(distances[rank])
            score = float(max(0.0, 1.0 - dist))

            meta = self._lookup_metadata(item_id)
            results.append({
                "rank": rank + 1,
                "item_id": item_id,
                "distance": round(dist, 4),
                "similarity_score": round(score, 4),
                "metadata": meta,
            })
        return results

    def _lookup_metadata(self, item_id: str) -> dict[str, Any]:
        """Tra cuu thong tin anh tu co so du lieu SQLite neu co."""
        if not self.db_path or not self.db_path.exists():
            return {"item_id": item_id}

        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT item_id, category, q1, a1, q2, a2, entities_str, relative_path
            FROM general_info WHERE item_id = ?
            """,
            (item_id,),
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            return {
                "item_id": row[0],
                "category": row[1],
                "question_1": row[2],
                "answer_1": row[3],
                "question_2": row[4],
                "answer_2": row[5],
                "entities": [e.strip() for e in row[6].split(",") if e.strip()],
                "image_path": row[7],
            }
        return {"item_id": item_id}
