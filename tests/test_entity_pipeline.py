"""Kiem thu pipeline chuan hoa Entity, chong trung SHA-256 va truy xuat theo ID."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from SourceCode.preprocessing.catalog_io import CatalogTables

from SourceCode.preprocessing.entity_canonicalizer import (
    EntityCanonicalizer,
    is_noise_or_generic,
    split_candidate_phrases,
    strip_qa_boilerplate,
)
from SourceCode.preprocessing.vqa_entity_pipeline import build_cultural_entity_catalog
from SourceCode.retrieval.entity_space import EntityCatalogIndex, reciprocal_rank_fusion


class CatalogIntegrityTests(unittest.TestCase):
    def test_prior_assets_do_not_mask_new_bytes_at_same_size(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds, out = root / "ds", root / "catalog"
            (ds / "images").mkdir(parents=True)
            (ds / "annotations").mkdir()
            (ds / "annotations" / "vietnamese_vqa_dataset.json").write_bytes(b"[]")
            path = ds / "images" / "image.bmp"
            Image.new("RGB", (16, 16), "red").save(path)
            build_cultural_entity_catalog(ds, out)
            original = CatalogTables.read(out).image_assets[0]
            Image.new("RGB", (16, 16), "blue").save(path)
            self.assertEqual(path.stat().st_size, original["byte_size"])
            build_cultural_entity_catalog(ds, out, prior_assets_path=out / "image_assets.jsonl")
            updated = CatalogTables.read(out).image_assets[0]
            self.assertNotEqual(updated["asset_id"], original["asset_id"])
            self.assertEqual(updated["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())

    def test_failed_table_write_invalidates_ready_and_preserves_old_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            summary = {"schema_version": "cs406-entity-catalog-v1", "gallery_id": "a", "dataset_revision": "b"}
            tables = CatalogTables(entities=[{"canonical_name": "Áo dài"}])
            tables.publish(folder, summary)
            snapshot = (folder / "entities.jsonl").read_bytes()
            tables.entities.append({"invalid": object()})
            with self.assertRaises(TypeError):
                tables.publish(folder, summary)
            self.assertFalse((folder / "READY").exists())
            self.assertEqual((folder / "entities.jsonl").read_bytes(), snapshot)
            self.assertEqual(len(list(folder.iterdir())), 9)


def _write_jpeg(path: Path, color: tuple[int, int, int]) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (16, 16), color=color)
    img.save(path, format="JPEG")
    return path.read_bytes()


def _build_fixture(root: Path) -> None:
    """Tạo ảnh và chia tập để kiểm tra trùng byte giữa các chủ đề."""
    img_a1 = root / "images" / "am_thuc" / "banh_chung_Tet" / "000001.jpg"
    img_a2 = root / "images" / "le_hoi" / "le_hoi_banh_chung" / "000002.jpg"
    raw_a = _write_jpeg(img_a1, (200, 50, 50))
    img_a2.parent.mkdir(parents=True, exist_ok=True)
    img_a2.write_bytes(raw_a)

    # Chú thích dài chứa cả vật thể phụ.
    img_b = root / "images" / "nhac_cu" / "dan_tranh" / "000003.jpg"
    _write_jpeg(img_b, (50, 200, 50))

    # Hai ảnh có nhãn chuẩn làm căn cứ phục hồi dấu của nhãn thứ ba.
    img_c1 = root / "images" / "am_thuc" / "banh_cuốn" / "000004.jpg"
    img_c2 = root / "images" / "am_thuc" / "banh_cuốn" / "000005.jpg"
    img_c_fb = root / "images" / "am_thuc" / "banh_cuốn" / "000006.jpg"
    _write_jpeg(img_c1, (10, 20, 200))
    _write_jpeg(img_c2, (15, 25, 210))
    _write_jpeg(img_c_fb, (20, 30, 220))

    # Ảnh thiếu nhãn vẫn phải xuất hiện trong hàng chờ kiểm tra.
    img_missing = root / "images" / "kien_truc" / "chùa_Mot_Cot" / "000007.jpg"
    _write_jpeg(img_missing, (100, 100, 100))

    vqa_rows = _annotation_rows()
    (root / "annotations").mkdir(parents=True, exist_ok=True)
    (root / "annotations" / "vietnamese_vqa_dataset.json").write_text(
        json.dumps(vqa_rows, ensure_ascii=False), encoding="utf-8"
    )
    (root / "cultural_kb").mkdir(parents=True, exist_ok=True)
    (root / "cultural_kb" / "vietnamese_cultural_knowledge.json").write_text(
        json.dumps({"objects": {"bánh chưng": {"name": "bánh chưng", "description": "Bánh Tết"}}}, ensure_ascii=False),
        encoding="utf-8",
    )
    (root / "splits").mkdir(parents=True, exist_ok=True)
    (root / "splits" / "train_data.json").write_text(
        json.dumps([vqa_rows[0], vqa_rows[2], vqa_rows[3], vqa_rows[4]], ensure_ascii=False), encoding="utf-8"
    )
    (root / "splits" / "val_data.json").write_text(json.dumps([vqa_rows[5]], ensure_ascii=False), encoding="utf-8")
    (root / "splits" / "test_data.json").write_text(json.dumps([vqa_rows[1]], ensure_ascii=False), encoding="utf-8")


def _annotation_rows() -> list[dict[str, object]]:
    """Sáu nhãn theo thứ tự ảnh, bao gồm bản trùng và một nhãn thiếu dấu."""
    return [
        {
            "image_id": "000001",
            "image_path": "data/images/am_thuc/banh_chung_Tet/000001.jpg",
            "category": "am_thuc",
            "keyword": "banh chung Tet",
            "metadata": {"annotation_quality": "high"},
            "cultural_context": {"primary_cultural_objects": ["bánh chưng", "lá dong", "nước chấm"]},
            "questions": [
                {"question_id": 1, "question_type": "identification", "question": "Đây là gì?", "answer": "Đây là một chiếc bánh chưng."},
                {"question_id": 2, "question_type": "description", "question": "Hình ảnh này thể hiện điều gì?", "answer": "Gói bánh chưng ngày Tết."},
            ],
        },
        {
            "image_id": "000002",
            "image_path": "data/images/le_hoi/le_hoi_banh_chung/000002.jpg",
            "category": "le_hoi",
            "keyword": "le hoi banh chung",
            "metadata": {"annotation_quality": "high"},
            "cultural_context": {"primary_cultural_objects": ["bánh chưng"]},
            "questions": [
                {"question_id": 1, "question_type": "identification", "question": "Đây là gì?", "answer": "Bánh chưng"},
                {"question_id": 2, "question_type": "description", "question": "Hình ảnh này thể hiện điều gì?", "answer": "Lễ hội gói bánh chưng."},
            ],
        },
        {
            "image_id": "000003",
            "image_path": "data/images/nhac_cu/dan_tranh/000003.jpg",
            "category": "nhac_cu",
            "keyword": "Vietnamese zither",
            "metadata": {"annotation_quality": "high"},
            "cultural_context": {"primary_cultural_objects": ["đàn tranh", "người phụ nữ", "cây xanh", "áo dài", "quạt nan lạ"]},
            "questions": [
                {"question_id": 1, "question_type": "identification", "question": "Đây là gì?", "answer": "Đàn tranh"},
                {"question_id": 2, "question_type": "description", "question": "Hình ảnh này thể hiện điều gì?", "answer": "Nghệ sĩ đang gảy đàn tranh."},
            ],
        },
        {
            "image_id": "000004",
            "image_path": "data/images/am_thuc/banh_cuốn/000004.jpg",
            "category": "am_thuc",
            "keyword": "banh cuốn",
            "metadata": {"annotation_quality": "high"},
            "cultural_context": {"primary_cultural_objects": ["bánh cuốn", "nước chấm"]},
            "questions": [
                {"question_id": 1, "question_type": "identification", "question": "Đây là gì?", "answer": "Bánh cuốn"},
                {"question_id": 2, "question_type": "description", "question": "Hình ảnh này thể hiện điều gì?", "answer": "Đĩa bánh cuốn nóng."},
            ],
        },
        {
            "image_id": "000005",
            "image_path": "data/images/am_thuc/banh_cuốn/000005.jpg",
            "category": "am_thuc",
            "keyword": "banh cuốn",
            "metadata": {"annotation_quality": "high"},
            "cultural_context": {"primary_cultural_objects": ["bánh cuốn"]},
            "questions": [
                {"question_id": 1, "question_type": "identification", "question": "Đây là gì?", "answer": "Bánh cuốn"},
                {"question_id": 2, "question_type": "description", "question": "Hình ảnh này thể hiện điều gì?", "answer": "Bánh cuốn buổi sáng."},
            ],
        },
        {
            "image_id": "000006",
            "image_path": "data/images/am_thuc/banh_cuốn/000006.jpg",
            "category": "am_thuc",
            "keyword": "banh cuốn",
            "metadata": {"annotation_quality": "fallback"},
            "cultural_context": {"primary_cultural_objects": ["banh cuốn"]},
            "questions": [
                {"question_id": 1, "question_type": "identification", "question": "Đây là gì?", "answer": "banh cuốn"},
                {"question_id": 2, "question_type": "description", "question": "Hình ảnh này thể hiện điều gì?", "answer": "Món ăn banh cuốn."},
            ],
        },
    ]


class EntityPipelineTests(unittest.TestCase):
    """Kiem thu chuan hoa entity, chong ro ri duplicate va truy xuat JSONL."""

    def test_boilerplate_and_noise_pruning(self) -> None:
        self.assertEqual(strip_qa_boilerplate("Đây là một chiếc bánh chưng."), "bánh chưng")
        self.assertEqual(split_candidate_phrases("Hình ảnh về thúng chai và hồ hoàn kiếm."), ["Thuyền thúng", "Hồ Gươm"])
        self.assertEqual(split_candidate_phrases("Người phụ nữ mặc áo dài truyền thống."), ["Áo dài"])
        self.assertEqual(split_candidate_phrases("Một gia đình Việt Nam."), ["Gia đình Việt Nam"])
        self.assertEqual(split_candidate_phrases("Ngày 20/11 và Ngày 8/3 (biểu tượng)"), ["Ngày 20/11", "Ngày 8/3"])
        self.assertTrue(is_noise_or_generic("cây xanh"))
        self.assertTrue(is_noise_or_generic("nước chấm"))
        self.assertTrue(is_noise_or_generic("2024"))
        self.assertTrue(is_noise_or_generic("9 năm 2023"))
        self.assertFalse(is_noise_or_generic("Áo dài"))

    def test_end_to_end_dedup_normalization_and_retrieval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dataset_root = Path(tmp) / "dataset"
            out_dir = Path(tmp) / "catalog"
            _build_fixture(dataset_root)

            summary = build_cultural_entity_catalog(dataset_root, out_dir, min_entity_support=1)
            self.assertEqual(summary["disk_image_files"], 7)
            self.assertEqual(summary["unique_assets"], 6)
            self.assertEqual(summary["duplicate_groups"], 1)
            self.assertEqual(summary["duplicate_across_splits"], 1)
            self.assertEqual(summary["duplicate_across_categories"], 1)

            index = EntityCatalogIndex.from_directory(out_dir, verify_hashes=True)
            self.assertEqual(len(index.gallery_items), 6)
            self.assertEqual(len(index.general_info), 6)

            # Khong giu nhieu nen vao catalog chinh
            names = {row["canonical_name"] for row in index.entities.values()}
            self.assertIn("Bánh chưng", names)
            self.assertIn("Đàn tranh", names)
            self.assertIn("Áo dài", names)
            self.assertIn("Bánh cuốn", names)
            self.assertIn("Chùa Một Cột", names)
            self.assertNotIn("Cây xanh", names)
            self.assertNotIn("Người phụ nữ", names)
            self.assertNotIn("Nước chấm", names)

            # Ban fallback khong dau phai gop chung entity_id voi ban chuan "Bánh cuốn"
            hits = index.search_by_entity("banh cuon", top_k=10)
            self.assertEqual(len(hits), 3)
            self.assertEqual({h.primary_entity_name for h in hits}, {"Bánh cuốn"})

            # Bo phieu entity va RRF hoat dong dung
            bc_hits = index.search_by_entity("Bánh chưng", top_k=5)
            self.assertEqual(len(bc_hits), 1)
            self.assertEqual(bc_hits[0].q1_answer, "Đây là một chiếc bánh chưng.")
            fused = reciprocal_rank_fusion([[bc_hits[0].item_id, hits[0].item_id], [hits[0].item_id]], k=60)
            self.assertEqual(fused[0][0], hits[0].item_id)

            reranked = index.rerank_by_entity_voting(
                [(hits[0].item_id, 0.9), (bc_hits[0].item_id, 0.85), (hits[1].item_id, 0.8), (hits[2].item_id, 0.7)],
                top_k=3,
            )
            self.assertEqual(reranked[0].primary_entity_name, "Bánh cuốn")

    def test_tampered_jsonl_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dataset_root = Path(tmp) / "dataset"
            out_dir = Path(tmp) / "catalog"
            _build_fixture(dataset_root)
            build_cultural_entity_catalog(dataset_root, out_dir, min_entity_support=1)
            (out_dir / "entities.jsonl").write_text("{}\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                EntityCatalogIndex.from_directory(out_dir, verify_hashes=True)

    def test_min_support_prunes_singletons_and_majority_category_sets_type(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dataset_root = Path(tmp) / "dataset"
            out_dir = Path(tmp) / "catalog"
            _build_fixture(dataset_root)
            summary = build_cultural_entity_catalog(dataset_root, out_dir, min_entity_support=3)
            self.assertEqual(summary["unique_assets"], 6)
            index = EntityCatalogIndex.from_directory(out_dir, verify_hashes=True)
            names = {row["canonical_name"]: row for row in index.entities.values()}
            self.assertNotIn("Quạt nan lạ", names)
            self.assertIn("Áo dài", names)
            self.assertIn("Bánh chưng", names)
            self.assertEqual(names["Bánh chưng"]["entity_type"], "food")

    def test_vietnamese_diacritic_collision_and_generic_guard(self) -> None:
        canonicalizer = EntityCanonicalizer(
            kb_data={},
            folder_consensus={
                ("nhac_cu", "dan_tranh"): "Đàn tranh",
                ("doi_song", "cho_noi"): "Chợ nổi Cần Thơ",
                ("am_thuc", "banh_cuon"): "Bánh cuốn",
                ("am_thuc", "com_tam"): "Cơm tấm",
                ("phong_canh", "dot_lua"): "Lửa",
            },
        )
        canonicalizer.fit_core_vocabulary(
            [
                {
                    "category": "nhac_cu",
                    "keyword": "dan_tranh",
                    "questions": [{"question_id": 1, "question_type": "identification", "answer": "Đàn tranh"}],
                    "cultural_context": {"primary_cultural_objects": ["Đàn tranh", "Đàn"]},
                },
                {
                    "category": "doi_song",
                    "keyword": "cho_noi",
                    "questions": [{"question_id": 1, "question_type": "identification", "answer": "Chợ nổi Cần Thơ"}],
                    "cultural_context": {"primary_cultural_objects": ["Chợ nổi Cần Thơ", "Chợ"]},
                },
                {
                    "category": "am_thuc",
                    "keyword": "banh_cuon",
                    "questions": [{"question_id": 1, "question_type": "identification", "answer": "Bánh cuốn"}],
                    "cultural_context": {"primary_cultural_objects": ["Bánh cuốn"]},
                },
            ],
            min_support=1,
        )
        # Tu chung 1 am tiet va nhieu dau khac nhau khong duoc map nham
        self.assertEqual(canonicalizer.match_core_entity("Một người đàn ông đang xem điện thoại."), "")
        self.assertEqual(canonicalizer.match_core_entity("Cho bò ăn"), "")
        self.assertEqual(canonicalizer.match_core_entity("Chó sói đồng cỏ"), "")
        self.assertEqual(canonicalizer.match_core_entity("Bông lúa chín"), "")
        self.assertEqual(canonicalizer.resolve_name("Lúa"), "")
        self.assertEqual(canonicalizer.resolve_name("Cơm tằm"), "Cơm tằm")
        self.assertEqual(canonicalizer.resolve_name("com tam"), "Cơm tấm")
        # Phuc hoi dau tu mot phan khong dau & thuc the da am tiet van hoat dong chuan
        self.assertEqual(canonicalizer.resolve_name("banh cuốn"), "Bánh cuốn")
        self.assertEqual(canonicalizer.match_core_entity("Đây là một chiếc đàn tranh"), "Đàn tranh")
        self.assertEqual(canonicalizer.match_core_entity("Cảnh mua bán tại chợ nổi Cần Thơ"), "Chợ nổi Cần Thơ")



    def test_mpo_exif_inspection_and_sqlite_metadata_roundtrip(self) -> None:
        import io
        import sqlite3
        from SourceCode.preprocessing.prepare_metadata_db import build_metadata_database
        from SourceCode.preprocessing.vqa_entity_pipeline import _choose_safe_split, _inspect_image

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = root / "dataset"
            out_dir = root / "catalog"
            _build_fixture(ds)

            # Add an MPO + EXIF Orientation=6 image
            mpo_path = ds / "images" / "am_thuc" / "bánh_cuốn" / "mpo_exif6.jpg"
            mpo_path.parent.mkdir(parents=True, exist_ok=True)
            im1 = Image.new("RGB", (48, 32), (200, 100, 50))
            im2 = Image.new("RGB", (24, 16), (100, 50, 25))
            exif = Image.Exif()
            exif[274] = 6
            buf = io.BytesIO()
            im1.save(buf, format="MPO", save_all=True, append_images=[im2], exif=exif.tobytes())
            mpo_path.write_bytes(buf.getvalue())

            w, h, mime, ok = _inspect_image(mpo_path)
            self.assertTrue(ok)
            self.assertEqual(mime, "image/jpeg")
            self.assertEqual((w, h), (32, 48))

            split = _choose_safe_split(set(), "sha256:" + ("a" * 64))
            self.assertIn(split, ("train", "val", "test"))

            build_cultural_entity_catalog(ds, out_dir, min_entity_support=1)
            db_path = root / "metadata.db"
            build_metadata_database(out_dir, db_path)

            conn = sqlite3.connect(str(db_path))
            cur = conn.cursor()
            asset_rows = cur.execute("SELECT blob_uri, file_size FROM image_assets").fetchall()
            info_rows = cur.execute("SELECT q1, a1, entities_str, relative_path FROM general_info WHERE a1 <> ''").fetchall()
            conn.close()

            self.assertEqual(len(asset_rows), 7)
            self.assertTrue(all(uri and size > 0 for uri, size in asset_rows))
            self.assertGreater(len(info_rows), 0)
            self.assertTrue(all(rel for _, _, _, rel in info_rows))


if __name__ == "__main__":
    unittest.main()
