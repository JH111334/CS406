"""Kiểm tra đường đi từ ảnh gốc đến kết quả tìm kiếm."""
import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from SourceCode.retrieval.search_engine import ImageSearchEngine
from SourceCode.gallery import build, digest, load, retrieve


class GalleryTest(unittest.TestCase):
    """So khớp đường dẫn, thứ hạng và điều kiện từ chối chỉ mục."""

    def test_saved_hsv_ranking(self) -> None:
        """Tái lập thứ hạng ảnh 196 bằng chính đường truy xuất của ứng dụng."""
        root = Path(__file__).resolve().parents[1] / "results" / "vision"
        data = json.loads((root / "hsv.json").read_bytes())
        ids = list(data["counts"])
        counts = np.array(list(data["counts"].values()), dtype=np.float64)
        matrix = counts / counts.sum(axis=1, keepdims=True)
        engine = ImageSearchEngine(matrix.astype(np.float32), ids)
        files = {key: f"{key}.jpeg" for key in ids}
        with (root / "ranking.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        for metric in ("euclidean", "cosine"):
            reference = [row for row in rows if row["metric"] == metric]
            self.assertEqual(len(reference), 6)
            for k in range(1, 7):
                with self.subTest(metric=metric, k=k):
                    packet = retrieve(engine, files, data["query"], metric, k)
                    for hit, row in zip(packet["retrieved_evidence"], reference[:k], strict=True):
                        self.assertEqual(hit["image_path"], files[row["candidate"]])
                        self.assertEqual(hit["rank"], int(row["rank"]))
                        # Bảng công bố giữ bốn chữ số sau dấu phẩy.
                        self.assertAlmostEqual(hit["distance"], float(row["distance"]), delta=0.000051)

    def test_round_trip(self) -> None:
        """Loại bản trùng và ảnh truy vấn, kể cả khi K vượt số ứng viên."""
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

    def test_stable_ranking(self) -> None:
        """Các ảnh cùng màu có hạng theo thứ tự chỉ mục sau khi loại ảnh truy vấn."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "idx"
            for i in range(32):
                Image.new("RGB", (i + 1, 8), "red").save(root / f"ảnh-{i:02}.png")
            build(root, out)
            engine, files = load(root, out)
            self.assertEqual(len(files), 32)
            for key in files:
                expected = [other for other in files if other != key]
                for metric in ("euclidean", "cosine"):
                    for k in (1, 7, 31, 64):
                        hits = retrieve(engine, files, key, metric, k)["retrieved_evidence"]
                        self.assertEqual([h["item_id"] for h in hits], expected[:k])
                        self.assertTrue(all(h["distance"] == 0 for h in hits))
            for bad in (0, -1, True, 1.5):
                with self.assertRaises(ValueError):
                    retrieve(engine, files, key, "cosine", bad)

    def test_manifest_paths_and_shape(self) -> None:
        """Từ chối đường dẫn tuyệt đối, thoát thư mục và dữ liệu sai kiểu."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "idx"
            for color in ("red", "blue"):
                Image.new("RGB", (8, 8), color).save(root / f"{color}.png")
            build(root, out)
            manifest = out / "manifest.json"
            row = json.loads(manifest.read_bytes())
            key = digest(root / "red.png")
            for bad in ((root / "red.png").as_posix(), "idx/../red.png", "../red.png", None):
                row["files"][key] = bad
                manifest.write_text(json.dumps(row), encoding="utf8")
                with self.assertRaises(ValueError):
                    load(root, out)
            for bad_manifest in ({}, [], {"files": []}):
                manifest.write_text(json.dumps(bad_manifest), encoding="utf8")
                with self.assertRaises(ValueError):
                    load(root, out)

    def test_invalid_features_with_matching_digest(self) -> None:
        """Mã băm khớp vẫn chưa đủ khi ma trận sai kiểu, chiều hoặc chuẩn."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "idx"
            for color in ("red", "blue"):
                Image.new("RGB", (8, 8), color).save(root / f"{color}.png")
            build(root, out)
            manifest = out / "manifest.json"
            row = json.loads(manifest.read_bytes())
            feature = out / "features.npy"
            original = np.load(feature)
            for bad in (original.astype(int), original[:, :511], original * 2,
                        np.full_like(original, np.nan), -original):
                np.save(feature, bad)
                row["features"] = digest(feature)
                manifest.write_text(json.dumps(row), encoding="utf8")
                with self.assertRaises(ValueError):
                    load(root, out)
