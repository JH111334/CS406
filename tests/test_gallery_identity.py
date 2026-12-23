
"""Kiểm ID, dedup ảnh và quote entity."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from SourceCode.preprocessing.gallery_identity import build_gallery


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fixture(root: Path) -> tuple[str, Path]:
    asset = b"test-only-bytes"
    (root / "image.bin").write_bytes(asset)
    aid = "a_" + sha(asset)
    source = "https://vi.wikipedia.org/wiki/Mau"
    rows = {
        "documents": [
            {"doc_id": "d1", "source_revision": "1", "title": "Bài mẫu",
             "source_key": source, "metadata": {"canonical_uri": "source1"}},
            {"doc_id": "d2", "source_revision": "2", "title": "Bài mẫu",
             "source_key": source, "metadata": {"canonical_uri": "source2"}},
        ],
        "image_assets": [{"asset_id": aid, "sha256": sha(asset), "blob_uri": "image.bin"}],
        "document_images": [
            {"doc_id": doc, "occurrence_id": "o_" + doc, "asset_id": aid, "caption": caption,
             "section_key": "sec_000", "source_block_id": "img1", "metadata": {}}
            for doc, caption in (("d1", "Đây là Khuê Văn Các."), ("d2", "Khuê Văn Cách"))
        ],
    }
    manifest = {
        "schema_version": "semeval-v2.2", "input_sha256": "a" * 64,
        "counts": {"holds": 2}, "files": {},
    }
    for key, values in rows.items():
        data = "".join(json.dumps(value) + "\n" for value in values).encode()
        filename = key + ".jsonl"
        (root / filename).write_bytes(data)
        manifest["counts"][key] = len(values)
        manifest["files"][filename] = {"bytes": len(data), "sha256": sha(data)}
    (root / "MANIFEST.json").write_text(json.dumps(manifest), encoding="utf8")
    (root / "READY").touch()
    lexicon = root / "lexicon.json"
    lexicon.write_text(json.dumps([
        {"entity_id": "local:khue-van-cac", "label": "Khuê Văn Các", "aliases": [" Bài mẫu "]}
    ]), encoding="utf8")
    return aid, lexicon


class GalleryIdentityTest(unittest.TestCase):
    def test_same_asset_keeps_origins_and_exact_quotes(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            aid, lexicon = fixture(root)
            report = build_gallery(root, root / "out", lexicon)
            item = json.loads((root / "out/gallery_items.jsonl").read_bytes())
            self.assertEqual((report["items"], report["occurrences"], report["mentions"]), (1, 2, 3))
            self.assertEqual(item["asset_id"], aid)
            self.assertFalse(item["is_searchable"])
            origins = item["metadata"]["source_occurrences"]
            self.assertEqual({o["doc_id"] for o in origins}, {"d1", "d2"})
            mention = origins[0]["entity_mentions"][1]
            self.assertEqual(
                origins[0]["source_caption_nfc"][mention["start"]:mention["end"]],
                mention["quote"],
            )
            self.assertEqual(mention["status"], "CANDIDATE")
            self.assertEqual(origins[0]["entity_mentions"][0]["entity_id"], mention["entity_id"])
            self.assertEqual(origins[0]["entity_mentions"][0]["entity_id"],
                             origins[1]["entity_mentions"][0]["entity_id"])
            build_gallery(root, root / "replay")
            second = json.loads((root / "replay/gallery_items.jsonl").read_bytes())
            self.assertEqual(second["item_id"], item["item_id"])

    def test_tampered_image_rejected_before_writes(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            fixture(root)
            (root / "image.bin").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "GALLERY_ASSET_HASH_MISMATCH"):
                build_gallery(root, root / "out")
            self.assertFalse((root / "out").exists())

    def test_ambiguous_alias_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            _, lexicon = fixture(root)
            entries = json.loads(lexicon.read_bytes())
            entries.append({"entity_id": "other", "label": "khác", "aliases": ["KHUÊ VĂN CÁC"]})
            lexicon.write_text(json.dumps(entries), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "AMBIGUOUS_ENTITY_ALIAS"):
                build_gallery(root, root / "out", lexicon)

    def test_canonical_sha256_prefix_metadata_only_gate_and_mpo_summary(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            asset = b"canonical-test-bytes"
            (root / "image.jpg").write_bytes(asset)
            digest = sha(asset)
            aid = f"sha256:{digest}"
            source = "https://vi.wikipedia.org/wiki/Mau"
            rows = {
                "documents": [
                    {
                        "doc_id": "doc:1",
                        "source_revision": "1",
                        "title": "Chùa Một Cột",
                        "source_key": source,
                        "metadata": {"canonical_uri": "source1"},
                    }
                ],
                "image_assets": [{"asset_id": aid, "sha256": digest, "blob_uri": "image.jpg"}],
                "document_images": [
                    {
                        "doc_id": "doc:1",
                        "occurrence_id": "o_1",
                        "asset_id": aid,
                        "caption": "Chùa Một Cột",
                        "section_key": "sec_000",
                        "source_block_id": "img1",
                        "metadata": {
                            "source_media": {"mpo_normalized": True, "exif_transposed": True},
                            "normalized_derivative": {"verified": True, "derived_sha256": "f" * 64},
                        },
                    }
                ],
            }
            manifest = {
                "schema_version": "semeval-v2.2",
                "ingest_mode": "byte_verified",
                "input_sha256": "a" * 64,
                "counts": {"holds": 0},
                "files": {},
            }
            for key, values in rows.items():
                data = "".join(json.dumps(value) + "\n" for value in values).encode()
                filename = key + ".jsonl"
                (root / filename).write_bytes(data)
                manifest["counts"][key] = len(values)
                manifest["files"][filename] = {"bytes": len(data), "sha256": sha(data)}
            (root / "MANIFEST.json").write_text(json.dumps(manifest), encoding="utf8")
            (root / "READY").touch()

            out = root / "gallery_ok"
            res = build_gallery(root, out)
            self.assertEqual(res["items"], 1)
            self.assertEqual(
                res["asset_verification_summary"],
                {"mpo_normalized_items": 1, "exif_transposed_items": 1, "derived_rgb_items": 1},
            )

            # metadata_only bundle must fail-closed
            manifest["ingest_mode"] = "metadata_only"
            (root / "MANIFEST.json").write_text(json.dumps(manifest), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "METADATA_ONLY_BUNDLE_REQUIRES_REMOTE_BYTES"):
                build_gallery(root, root / "gallery_blocked")
