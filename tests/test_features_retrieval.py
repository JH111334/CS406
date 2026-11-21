"""Kiem thu don vi cho module trich xuat histogram, search engine va evidence packager."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

try:
    from cs406_visual_retrieval.evidence.evidence_packager import package_retrieval_evidence
    from cs406_visual_retrieval.features.build_index import load_feature_index, save_feature_index
    from cs406_visual_retrieval.features.extract_histogram import extract_hsv_histogram
    from cs406_visual_retrieval.retrieval.search_engine import ImageSearchEngine
except ImportError:
    from evidence.evidence_packager import package_retrieval_evidence
    from features.build_index import load_feature_index, save_feature_index
    from features.extract_histogram import extract_hsv_histogram
    from retrieval.search_engine import ImageSearchEngine


class TestFeaturesAndRetrieval(unittest.TestCase):
    def setUp(self):
        self.test_img = Image.new("RGB", (64, 64), color=(255, 0, 0))

    def test_extract_histogram_shape_and_norm(self):
        vec = extract_hsv_histogram(self.test_img)
        self.assertEqual(vec.shape, (512,))
        self.assertAlmostEqual(float(np.sum(vec)), 1.0, places=4)

    def test_index_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            feats = np.random.rand(5, 512).astype(np.float32)
            ids = [f"item_{i}" for i in range(5)]

            f_path, i_path = save_feature_index(feats, ids, tmp_path)
            self.assertTrue(f_path.exists())
            self.assertTrue(i_path.exists())

            loaded_feats, loaded_ids = load_feature_index(tmp_path)
            self.assertEqual(loaded_feats.shape, (5, 512))
            self.assertEqual(loaded_ids, ids)

    def test_search_engine_top_k(self):
        feats = np.zeros((10, 512), dtype=np.float32)
        feats[3] = 1.0  # Hoan toan giong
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
