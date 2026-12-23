"""Đối chiếu đặc trưng màu, thứ hạng và gói bằng chứng."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from SourceCode.evidence.evidence_packager import package_retrieval_evidence
from SourceCode.features.build_index import load_feature_index, save_feature_index
from SourceCode.features.extract_histogram import extract_hsv_histogram
from SourceCode.retrieval.search_engine import ImageSearchEngine
from scripts.verify_system_paths_integrity import _verify_sqlite_entity_roundtrip


class TestFeaturesAndRetrieval(unittest.TestCase):
    """Kiểm tra từng bước từ điểm ảnh đến gói bằng chứng."""

    def test_rgb_bins_and_input_contract(self) -> None:
        """Ba màu cơ bản có sắc độ OpenCV lần lượt bằng 0, 60 và 120."""
        pixels = np.array([[[255, 0, 0], [0, 255, 0], [0, 0, 255]]], dtype=np.uint8)
        vec = extract_hsv_histogram(pixels)
        np.testing.assert_array_equal(np.flatnonzero(vec), [63, 191, 383])
        np.testing.assert_allclose(vec[vec > 0], 1 / 3)
        for bad in (pixels.astype(float), pixels[:0], pixels[:, :, :2]):
            with self.assertRaises(ValueError):
                extract_hsv_histogram(bad)
        with self.assertRaises(ValueError):
            extract_hsv_histogram(pixels, bins=(0, 8, 8))

    def test_scale_and_stable_order(self) -> None:
        """Đổi thang đo và đổi khoảng cách vẫn giữ thứ tự của cặp đồng hạng."""
        for scale in (1e-30, 1.0, 1e30):
            data = np.array([[0, 1], [1, 0], [1, 0], [-1, 0]], dtype=np.float32) * scale
            engine = ImageSearchEngine(data, ["a", "b", "c", "d"])
            query = data[1].copy()
            data[:] = 0
            for metric in ("euclidean", "cosine") * 2:
                hits = engine.search(query, 20, metric)
                self.assertEqual([h["item_id"] for h in hits], list("bcad"))
                self.assertTrue(all(np.isfinite(h["distance"]) for h in hits))
                if metric == "cosine":
                    self.assertEqual([h["distance"] for h in hits], [0, 0, 1, 2])

    def test_invalid_index_and_query(self) -> None:
        """Từ chối dữ liệu sai trước khi xuất chỉ mục hoặc trả thứ hạng."""
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "index"
            for ids in (["a"], ["a", "a"], ["a", " "]):
                with self.assertRaises(ValueError):
                    save_feature_index(np.eye(2), ids, out)
                self.assertFalse(out.exists())
            _, path = save_feature_index(np.eye(2), ["a", "b"], out)
            path.write_text('{"a": 1, "b": 2}', encoding="utf8")
            with self.assertRaises(ValueError):
                load_feature_index(out)
        engine = ImageSearchEngine(np.eye(2), ["a", "b"])
        for vector in ([0, 0], [np.inf, 1], [np.nan, 0], [1j, 0], [1, 2, 3]):
            with self.assertRaises(ValueError):
                engine.search(np.asarray(vector), metric="cosine")
        with self.assertRaises(ValueError):
            engine.search(np.ones(2), top_k=True)

    def test_sqlite_evidence_joins_images_without_exposing_answers(self) -> None:
        checks, telemetry = _verify_sqlite_entity_roundtrip()
        self.assertEqual(telemetry["sqlite_general_info_rows"], 2)
        self.assertTrue(all(checks.values()), checks)

    def setUp(self):
        self.test_img = Image.new("RGB", (64, 64), color=(255, 0, 0))

    def test_extract_histogram_shape_and_norm(self):
        vec = extract_hsv_histogram(self.test_img)
        self.assertEqual(vec.shape, (512,))
        self.assertAlmostEqual(float(np.sum(vec)), 1.0, places=4)

    def test_index_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            feats = np.random.default_rng(406).random((5, 512), dtype=np.float32)
            ids = [f"item_{i}" for i in range(5)]

            f_path, i_path = save_feature_index(feats, ids, tmp_path)
            self.assertTrue(f_path.exists())
            self.assertTrue(i_path.exists())

            loaded_feats, loaded_ids = load_feature_index(tmp_path)
            self.assertEqual(loaded_feats.shape, (5, 512))
            np.testing.assert_array_equal(loaded_feats, feats)
            self.assertEqual(loaded_ids, ids)

    def test_search_engine_top_k(self):
        feats = np.zeros((10, 512), dtype=np.float32)
        feats[3] = 1.0  # Trùng vector truy vấn
        ids = [f"img_{i}" for i in range(10)]

        engine = ImageSearchEngine(feats, ids)
        query = np.ones(512, dtype=np.float32)
        results = engine.search(query, top_k=3, metric="euclidean")

        self.assertEqual(len(results), 3)
        self.assertEqual(results[0]["item_id"], "img_3")
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED_SEARCH_METRIC"):
            engine.search(query, metric="typo")

    def test_evidence_packager(self):
        retrieved = [
            {
                "rank": 1,
                "item_id": "item_001",
                "similarity_score": 0.95,
                "distance": 0.05,
                "metadata": {
                    "category": "Di tích",
                    "entities": ["Chùa Một Cột", "Hà Nội"],
                    "question_1": "Đây là đâu?",
                    "answer_1": "Chùa Một Cột",
                },
            }
        ]
        packet = package_retrieval_evidence(
            query_id="q_test",
            query_text="Chùa Một Cột",
            retrieved_items=retrieved,
            top_k=1,
        )
        self.assertEqual(packet["schema_version"], "1.0")
        self.assertEqual(packet["query"]["query_id"], "q_test")
        self.assertEqual(len(packet["retrieved_evidence"]), 1)
        self.assertEqual(packet["retrieved_evidence"][0]["vqa_context"], {})
        self.assertIn("Chùa Một Cột", packet["summary"]["unique_entities_found"])


if __name__ == "__main__":
    unittest.main()
