"""Kiểm tra đường đi từ ảnh gốc đến kết quả tìm kiếm."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from SourceCode.gallery import build, load, retrieve


class GalleryTest(unittest.TestCase):
    def test_round_trip(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "idx"
            for n, color in enumerate(["red", "blue", "green", "red"]):
                Image.new("RGB", (12, 12), color).save(root / f"{n}.png")
            build(root, out)
            engine, files = load(root, out)
            self.assertEqual(len(files), 3)
            key = next(iter(files))
            results = []
            for metric in ("euclidean", "cosine", "euclidean"):
                hits = retrieve(engine, files, key, metric, 6)["retrieved_evidence"]
                self.assertEqual([h["rank"] for h in hits], [1, 2])
                self.assertTrue(all(h["item_id"] != key and not h["vqa_context"] for h in hits))
                results.append(hits)
            self.assertEqual(results[0], results[2])
            (out / "ids.json").write_text("[]")
            with self.assertRaises(ValueError):
                load(root, out)
