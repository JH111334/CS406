"""Kiem thu hop nhat Vision Entity JSONL voi bang Entity ID local va pre-region-veto."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

try:
    from cs406_visual_retrieval.preprocessing.vision_entity_merger import merge_vision_entities
    from cs406_visual_retrieval.preprocessing.vqa_entity_pipeline import build_cultural_entity_catalog
    from cs406_visual_retrieval.retrieval.entity_space import EntityCatalogIndex
except ImportError:
    from preprocessing.vision_entity_merger import merge_vision_entities
    from preprocessing.vqa_entity_pipeline import build_cultural_entity_catalog
    from retrieval.entity_space import EntityCatalogIndex


class VisionEntityMergerTests(unittest.TestCase):
    """Dam bao merge JSONL tu Kaggle T4 giu dung khoa ngoai, entity_id va chan nhieu."""

    def test_merge_corrects_fallback_and_vetoes_noise(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = root / "ds"
            cat_v1 = root / "cat_v1"
            cat_v2 = root / "cat_v2"
            for i, col in enumerate(((200, 30, 30), (30, 200, 30)), start=1):
                p = ds / "images" / "am_thuc" / "banh_chung" / f"00000{i}.jpg"
                p.parent.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (16, 16), col).save(p, format="JPEG")

            vqa = [
                {
                    "image_id": "000001",
                    "image_path": "data/images/am_thuc/banh_chung/000001.jpg",
                    "category": "am_thuc",
                    "keyword": "banh chung",
                    "metadata": {"annotation_quality": "high"},
                    "cultural_context": {"primary_cultural_objects": ["Bánh chưng"]},
                    "questions": [{"question_id": 1, "question_type": "identification", "question": "Đây là gì?", "answer": "Bánh chưng"}],
                },
                {
                    "image_id": "000002",
                    "image_path": "data/images/am_thuc/banh_chung/000002.jpg",
                    "category": "am_thuc",
                    "keyword": "banh chung",
                    "metadata": {"annotation_quality": "fallback"},
                    "cultural_context": {"primary_cultural_objects": []},
                    "questions": [{"question_id": 1, "question_type": "identification", "question": "Đây là gì?", "answer": "banh chung"}],
                },
            ]
            (ds / "annotations").mkdir(parents=True, exist_ok=True)
            (ds / "annotations" / "vietnamese_vqa_dataset.json").write_text(json.dumps(vqa, ensure_ascii=False), encoding="utf-8")
            (ds / "cultural_kb").mkdir(parents=True, exist_ok=True)
            (ds / "cultural_kb" / "vietnamese_cultural_knowledge.json").write_text("{}", encoding="utf-8")
            (ds / "splits").mkdir(parents=True, exist_ok=True)
            for fn in ("train_data.json", "val_data.json", "test_data.json"):
                (ds / "splits" / fn).write_text(json.dumps(vqa[:1] if fn == "train_data.json" else vqa[1:], ensure_ascii=False), encoding="utf-8")

            build_cultural_entity_catalog(ds, cat_v1, min_entity_support=1)
            items = [json.loads(l) for l in (cat_v1 / "gallery_items.jsonl").read_text(encoding="utf-8").splitlines()]
            high_item = next(x for x in items if x["vqa_quality"] == "high")
            fb_item = next(x for x in items if x["vqa_quality"] == "fallback")

            vision_out = root / "vision_shard_0.jsonl"
            vision_rows = [
                # Confirm high item va them vat the noi bat, dong thoi chan nhieu "cây xanh", CJK va echo
                {
                    "item_id": high_item["item_id"],
                    "asset_id": high_item["asset_id"],
                    "vision_primary": "Bánh chưng",
                    "vision_objects": ["Cây xanh", "Nón lá", "Vật thể phụ nếu rõ", "僧人", "Candle"],
                    "raw_json_ok": True,
                },
                # Sua fallback item thanh entity dung do VLM phat hien truc tiep tu anh
                {
                    "item_id": fb_item["item_id"],
                    "asset_id": fb_item["asset_id"],
                    "vision_primary": "Mâm ngũ quả",
                    "vision_objects": ["Hoa sen"],
                    "raw_json_ok": True,
                },
            ]
            vision_out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in vision_rows), encoding="utf-8")

            summary = merge_vision_entities(
                base_catalog_dir=cat_v1,
                vision_jsonl_paths=[vision_out],
                output_dir=cat_v2,
                min_new_entity_support=1,
            )
            self.assertEqual(summary["vision_confirmed_primary"], 1)
            self.assertEqual(summary["vision_corrected_primary"], 1)

            index = EntityCatalogIndex.from_directory(cat_v2, verify_hashes=True)
            names = {e["canonical_name"] for e in index.entities.values()}
            self.assertIn("Mâm ngũ quả", names)
            self.assertIn("Nón lá", names)
            self.assertNotIn("Cây xanh", names)
            self.assertNotIn("Vật thể phụ nếu rõ", names)
            self.assertNotIn("Candle", names)
            self.assertNotIn("僧人", names)
            self.assertEqual(index.gallery_items[fb_item["item_id"]]["primary_entity_name"], "Mâm ngũ quả")

            # Kiem tra cat singleton moi khi min_new_entity_support=5
            cat_v2_strict = root / "cat_v2_strict"
            merge_vision_entities(
                base_catalog_dir=cat_v1,
                vision_jsonl_paths=[vision_out],
                output_dir=cat_v2_strict,
                min_new_entity_support=5,
            )
            idx_strict = EntityCatalogIndex.from_directory(cat_v2_strict, verify_hashes=True)
            strict_names = {e["canonical_name"] for e in idx_strict.entities.values()}
            self.assertNotIn("Mâm ngũ quả", strict_names)
            self.assertIn("Bánh chưng", strict_names)


if __name__ == "__main__":
    unittest.main()
