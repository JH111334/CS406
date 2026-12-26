"""Đối chứng dương và âm cho chương trình kiểm tra kết quả."""
import unittest
from unittest.mock import patch

import review
from review import config

from review import by_key, records, select_runs, token_f1, verify_answers, verify_files, verify_retrieval


class ReviewTest(unittest.TestCase):
    """Mỗi ca chỉ thay một nguồn trong bộ nhớ, giữ nguyên tệp gốc."""

    def test_rank_partition(self) -> None:
        """Kiểm tra đủ tám hệ và thứ tự đầu vào không làm đổi các khoảng hạng."""
        rows = records("retrieval/all_runs.csv")
        breakdown = review.verify_depth()
        self.assertEqual(review.rank_breakdown(rows[::-1]), breakdown)
        self.assertEqual(len(breakdown), 8)
        for row in breakdown:
            total = sum(float(row[k]) for k in ("first", "ranks_2_5", "ranks_6_10", "outside_10"))
            self.assertAlmostEqual(total, 1, places=7)
        jina = by_key(breakdown, "system")["D2-JinaCLIPv2"]
        self.assertEqual(float(jina["first_given_hit"]), 65 / 208)

    def test_no_hits_and_corrupt_funnel(self) -> None:
        """Không chia cho 0 hoặc gộp hai mẫu số của quan hệ ảnh."""
        rows = records("retrieval/all_runs.csv")
        for row in rows:
            if row["system"] == "B0-BM25" and row["split"] == "test":
                for key in (*review.METRICS, "hit@1", "hit@5", "hit@10"):
                    row[key] = "0"
        result = by_key(review.rank_breakdown(rows), "system")["B0-BM25"]
        self.assertEqual((result["first_given_hit"], result["mrr_given_hit"]), ("", ""))
        self.assertEqual(review.verify_relations(), [581, 397, 46, 14, 6])
        path = "vision/relations.json"
        original = config(path)
        for key, invalid in (("by_occurrence", 482), ("vlm_checked", 6), ("asserted_links", 6)):
            with self.subTest(key=key), patch.object(
                review, "config", side_effect=lambda p, data={**original, key: invalid}: data if p == path else config(p)
            ):
                with self.assertRaises(ValueError):
                    review.verify_relations()

    def test_missing_runs_and_checkpoint_drift(self) -> None:
        """Từng lượt đầy đủ phải có đúng đối chứng và đúng trọng số."""
        path = "retrieval/all_runs.csv"
        runs = records(path)
        for i, row in enumerate(runs):
            if row["phase"] != "full":
                continue
            variants = [runs[:i] + runs[i + 1:]]
            if row["system"].startswith("Q"):
                variants.append(runs[:i] + [dict(row, weights_sha256="0" * 64)] + runs[i + 1:])
            for edited in variants:
                with self.subTest(index=i, size=len(edited)), patch.object(
                    review, "records", side_effect=lambda key, data=edited, target=path: data if key == target else records(key)
                ), self.assertRaises(ValueError):
                    verify_retrieval()

    def test_training_and_evaluation_contracts(self) -> None:
        """Phát hiện lô cuối bị bỏ, đổi tập và cấu hình sai."""
        for file, field, value in (
            ("train", "training_arguments.max_steps", 126),
            ("full_test", "tail_B3", 0),
            ("full_test", "split", "val"),
            ("stage2", "h1_rrf_k", 0),
            ("adapter_config", "r", 8),
            ("retrieval", "training.grad_accum", 4),
            ("retrieval", "dataset.test_queries", 999),
        ):
            path = f"config/{file}.json"
            edited = config(path)
            obj = edited
            *parents, last = field.split(".")
            for parent in parents:
                obj = obj[parent]
            obj[last] = value
            with self.subTest(field=field), patch.object(
                review, "config", side_effect=lambda key, data=edited, target=path: data if key == target else config(key)
            ), self.assertRaises(ValueError):
                (verify_retrieval if file == "retrieval" else verify_answers)()

    def test_incomplete_comparisons(self) -> None:
        """Bảng thiếu cặp hoặc lặp cặp dù đủ dòng đều phải bị loại."""
        for path in ("retrieval/paired_ci.csv", "retrieval/cross_paired_ci.csv", "vqa/report_ci.csv"):
            rows = records(path)
            for edited in (rows[1:], rows[1:] + [rows[-1]]):
                with self.subTest(table=path, size=len(edited)), patch.object(
                    review, "records", side_effect=lambda key, data=edited, target=path: data if key == target else records(key)
                ), self.assertRaises(ValueError):
                    (verify_answers if path.startswith("vqa") else verify_retrieval)()

    def test_manifest_coverage(self) -> None:
        """Bỏ một mục khỏi danh sách không được làm mất bước kiểm tra."""
        manifest = config("sha256.json")
        for path in manifest:
            edited = manifest.copy()
            del edited[path]
            with self.subTest(path=path), patch.object(review, "config", return_value=edited):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    verify_files()

    def test_evidence(self) -> None:
        verify_files()
        self.assertEqual(len(verify_retrieval()), 8)
        self.assertEqual(len(verify_answers()), 9)

    def test_full_test_excludes_validation_and_smoke(self) -> None:
        rows = records("retrieval/all_runs.csv")
        sample = select_runs(rows)
        self.assertEqual(sum(map(len, sample.values())), 16)
        rows.extend(row.copy() for row in rows.copy() if row["split"] == "val")
        self.assertEqual(select_runs(rows), sample)

    def test_seed_substitution_at_constant_size(self) -> None:
        rows = records("retrieval/all_runs.csv")
        row = next(r for r in rows if r["split"] == "test" and r["seed"] == "17")
        row["seed"] = "42"
        with self.assertRaisesRegex(ValueError, "seed"):
            select_runs(rows)

    def test_duplicate_and_nonfinite(self) -> None:
        with self.assertRaises(ValueError):
            by_key([{"id": "a"}, {"id": "a"}], "id")
        rows = records("retrieval/all_runs.csv")
        next(r for r in rows if r["split"] == "test")["mrr@10"] = "nan"
        with self.assertRaises(ValueError):
            select_runs(rows)

    def test_f1_preserves_multiplicity(self) -> None:
        self.assertEqual(token_f1("xe xe", "xe bò"), 0.5)
        self.assertEqual(token_f1("", "xe bò"), 0.0)
        self.assertEqual(token_f1("tuồng", "tuong"), 0.0)


if __name__ == "__main__":
    unittest.main()
