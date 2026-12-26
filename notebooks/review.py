"""Đọc bảng điểm và kiểm tra lại các phép tổng hợp trên CPU, không gọi mô hình."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from statistics import fmean, stdev
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
Row = dict[str, str]
METRICS = ("recall@1", "recall@5", "recall@10", "mrr@10")


def records(path: str) -> list[Row]:
    """Đọc CSV mà không chuyển chuỗi NA thành giá trị rỗng."""
    with (RESULTS / path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        require(bool(fields) and len(fields) == len(set(fields)), f"Sai tên cột {path}")
        rows = list(reader)
        require(bool(rows) and all(None not in r and None not in r.values() for r in rows),
                f"Bảng trống hoặc sai số cột {path}")
        return rows


def config(path: str) -> dict[str, Any]:
    """Đọc hồ sơ đã đóng gói cùng notebook."""
    return json.loads((RESULTS / path).read_bytes())


def require(ok: bool, message: str) -> None:
    """Vẫn kiểm tra khi Python chạy ở chế độ tối ưu."""
    if not ok:
        raise ValueError(message)


def close(value: float, expected: float, key: str, tol: float = 0.0000051) -> None:
    """So với sai số làm tròn của bảng nguồn."""
    require(math.isfinite(value) and abs(value - expected) <= tol,
            f"{key} lệch ({value} so với {expected})")


def by_key(rows: list[Row], field: str) -> dict[str, Row]:
    """Chặn khóa trùng trước khi lập chỉ mục."""
    index = {row[field]: row for row in rows}
    require(all(k and k.strip() for k in index) and bool(index) and len(index) == len(rows), f"Thiếu hoặc trùng {field}")
    return index


def select_runs(rows: list[Row], split: str = "test") -> dict[str, list[Row]]:
    """Mỗi bộ mã hóa có đúng tập seed quy định trong giao thức."""
    protocol = config("config/retrieval.json")
    require(split in ("test", "val"), "Sai tập truy vấn")
    training = protocol["training"]
    data = protocol["dataset"]
    batch = training["microbatch"] * training["grad_accum"]
    require((data["train_queries"], data["val_queries"], data["test_queries"],
             data["corpus_passages"], data["test_split_groups"]) == (10000, 1000, 1000, 50000, 829),
            "Sai phân tập Vi-WIT")
    require(batch == training["effective_batch_size"] == 16
            and training["steps_per_seed"] * batch == data["train_queries"]
            and (training["microbatch"], training["grad_accum"]) == (2, 8)
            and training["seeds"] == [17, 42, 73], "Sai lịch học truy xuất")
    groups: dict[str, list[Row]] = {name: [] for name in protocol["systems"]}
    for row in rows:
        if (row["phase"], row["split"]) != ("full", split):
            continue
        name = row["system"]
        require(name in groups, f"Hệ thống lạ {name}")
        require((row["queries"], row["passages"]) == ("1000", "50000"), "Sai kích thước Vi-WIT")
        r1, r5, r10, mrr = (float(row[key]) for key in METRICS)
        require(0 <= r1 <= r5 <= r10 <= 1 and r1 <= mrr <= r10, f"Sai điểm {name}")
        require(0 <= float(row["empty_rate"]) <= 1 - r10 + 1e-10, "Sai tỷ lệ danh sách rỗng")
        for k in (1, 5, 10):
            close(float(row[f"hit@{k}"]), float(row[f"recall@{k}"]), name)
        if name == "D2-JinaCLIPv2":
            model = protocol["systems"][name]
            require(float(row["selected_alpha"]) == model["alpha"] == 0.7
                    and model["alpha"] in model["alpha_grid"], "Sai trọng số ảnh")
        groups[name].append(row)
    for name, runs in groups.items():
        actual = sorted(int(row["seed"]) for row in runs)
        expected = training["seeds"] if name.startswith("Q") else [0]
        require(actual == expected == sorted(protocol["systems"][name]["seeds"]), f"Sai seed của {name}")
    return groups


def _verify_checkpoints(validation: dict[str, list[Row]], test: dict[str, list[Row]]) -> None:
    """Hai tập phải dùng cùng trọng số theo từng cặp mô hình và seed."""
    seen: set[str] = set()
    for name, rows in test.items():
        if not name.startswith("Q"):
            continue
        by_seed = by_key(validation[name], "seed")
        for row in rows:
            digest = row["weights_sha256"]
            require(bool(re.fullmatch("[a-f0-9]{64}", digest)) and digest not in seen
                    and digest == by_seed[row["seed"]]["weights_sha256"], f"Sai checkpoint {name}")
            seen.add(digest)


def _verify_intervals(summary: dict[str, Row]) -> None:
    """Đối chiếu hiệu A trừ B và khoảng 95% ở từng bảng đã xuất."""
    for table, count, metrics in (("paired_ci", 5, METRICS[2:]), ("cross_paired_ci", 12, METRICS)):
        pairs = records(f"retrieval/{table}.csv")
        unique = {(p["system_A"], p["system_B"]) for p in pairs}
        require(len(pairs) == len(unique) == count, f"Thiếu hoặc trùng cặp {table}")
        for pair in pairs:
            left, right = (summary[pair[k]] for k in ("system_A", "system_B"))
            for key in metrics:
                prefix = key.replace("recall@", "r").replace("@", "")
                delta = float(pair["delta_" + key])
                # Hai số trung bình và hiệu đều đã làm tròn tới năm chữ số.
                close(float(left[key]) - float(right[key]), delta, key, 0.0000151)
                lo, hi = (float(pair[prefix + "_ci95_" + suffix]) for suffix in ("low", "high"))
                require(-1 <= lo <= delta <= hi <= 1, f"Sai khoảng {key}")


def verify_retrieval() -> dict[str, Row]:
    """Tính lại trung bình, độ lệch chuẩn giữa seed và hiệu ghép cặp."""
    rows = records("retrieval/all_runs.csv")
    validation = select_runs(rows, "val")
    groups = select_runs(rows)
    _verify_checkpoints(validation, groups)
    summary = by_key(records("retrieval/summary.csv"), "system")
    spread = by_key(records("retrieval/seed_sd.csv"), "system")
    require(groups.keys() == summary.keys() and len(groups) == 8, "Thiếu bộ truy xuất")
    require(set(spread) == {k for k, v in groups.items() if len(v) > 1}, "Sai bảng độ lệch chuẩn")
    for name, runs in groups.items():
        target = summary[name]
        require(len(runs) == int(target["num_runs"]), name)
        require(sorted(int(r["seed"]) for r in runs) == sorted(map(int, target["seeds"].split(","))),
                "Sai seed trong bảng tổng")
        for key in METRICS:
            values = [float(row[key]) for row in runs]
            close(fmean(values), float(target[key]), name + key)
            if len(values) > 1:
                close(fmean(values), float(spread[name]["mean_" + key]), name + key)
                close(stdev(values), float(spread[name]["sd_" + key]), name + key)
        for key in ("query_p50_ms", "query_p95_ms"):
            close(fmean(float(row[key]) for row in runs), float(target[key]), key, 0.0051)
        peak = max(int(row["peak_vram_bytes"]) for row in runs) / 2**30
        close(peak, float(target["peak_vram_gib"]), name, 0.0051)
    _verify_intervals(summary)
    return summary


def _verify_schedule() -> None:
    """Đối chiếu cả lô cuối, nguồn trọng số và ngân sách chọn bằng chứng."""
    gen = config("config/generation.json")
    train = config("config/train.json")
    args = train["training_arguments"]
    test = config("config/full_test.json")
    stage = config("config/stage2.json")
    base, child = gen["G1_Q1"], gen["B1_B2_B3"]
    require(base["rows"] == gen["data"]["train"] == 94884
            and base["effective_batch"] == 16 and base["updates"] == math.ceil(base["rows"] / 16),
            "Sai lịch học G1")
    adapter = config("config/adapter_config.json")
    require((adapter["r"], adapter["lora_alpha"], adapter["lora_dropout"])
            == (base["rank"], base["alpha"], base["dropout"]) == (16, 32, 0.05),
            "Sai cấu hình LoRA")
    batch = args["per_device_train_batch_size"] * args["gradient_accumulation_steps"]
    require(child["rows"] == train["rows"] == 2017 and batch == 16
            and math.ceil(train["rows"] / batch) == child["updates"] == args["max_steps"]
            == train["optimizer_steps"] == 127, "Sai lịch học tiếp")
    require(test["split"] == "test" and test["n"] == gen["data"]["test"]
            and test["groups"] == gen["data"]["groups"] and test["overlap"] == gen["data"]["overlap_questions"]
            and test["batch"] == {"B1": 1, "B2": 1, "B3": 32}
            and test["n"] % test["batch"]["B3"] == test["tail_B3"], "Sai tập hoặc lô giải mã")
    h1 = test["h1"]
    require(test["runtime"]["model_signature"] == train["model"]
            and stage["h1_rrf_k"] == h1["rrf_k"] == 60
            and stage["max_docs"] == h1["h1_max_candidate_docs"] == 10
            and stage["max_units"] == h1["h1_candidate_units"] == 20
            and test["k"] == h1["max_evidence_passages"] == 4
            and test["max_evidence_tokens"] == h1["max_evidence_tokens"] == 1024, "Sai cấu hình truy xuất")


def verify_answers() -> dict[str, Row]:
    """Đối chiếu số câu, điểm từng nhánh và các chủ đề với bảng tổng."""
    _verify_schedule()
    models = by_key(records("vqa/models.csv"), "model")
    generation = config("config/generation.json")
    graph = config("vqa/graph.json")["overall"]
    n = generation["data"]["test"]
    require(len(models) == 9 and models.keys() == generation["models"].keys(), "Thiếu cấu hình VQA")
    require(graph["n"] == n == 20418 and graph["groups"] == 4263, "Sai mẫu số")
    require(all(int(m["n"]) == n for m in models.values()), "Sai số câu VQA")
    topics = by_key(records("vqa/topics.csv"), "id")
    require(len(topics) == 12 and sum(int(t["n"]) for t in topics.values()) == n, "Sai chủ đề")
    for arm in ("G1", "G1+Flat", "V6-RAFT", "B1", "B2", "B3"):
        score = sum(float(t[arm]) * int(t["n"]) for t in topics.values()) / n
        close(score, float(models[arm]["TokenF1_pct_A2"]), arm, 0.0051)
    for i, arm in enumerate(("B1", "B2", "B3")):
        for key, field in (("token_f1", "TokenF1_pct_A2"), ("em", "EM_pct_A2")):
            close(graph[key][i] * 100, float(models[arm][field]), arm, 1e-9)
    cases = config("vqa/cases.json")
    for arm, key in (("G1", "g1_correct"), ("G1+Flat", "flat_correct")):
        close(float(models[arm]["EM_pct_A2"]) * n / 100, cases[key], key)
    require(cases["g1_correct"] - cases["lost"] + cases["fixed"] == cases["flat_correct"]
            and 0 <= cases["recovered"] <= cases["lost"]
            and 0 <= cases["retained"] <= cases["fixed"], "Sai số câu đổi trạng thái")
    pairs = records("vqa/report_ci.csv")
    expected = {("E5_x100", "V6-RAFT", b) for b in ("G1", "G1+Flat")}
    expected.update(("F1_pp", "B2", b) for b in ("G1", "G1+Flat", "B1"))
    expected.update({("F1_pp", "B3", "B2"), ("F1_pp", "G1", "G0")})
    require(len(pairs) == len(expected) and {(p["metric"], p["a"], p["b"]) for p in pairs} == expected,
            "Sai danh sách đối chứng VQA")
    for pair in pairs:
        metric = "TokenF1_pct_A2" if pair["metric"] == "F1_pp" else "BERTScore_E5_F1_x100"
        delta = float(models[pair["a"]][metric]) - float(models[pair["b"]][metric])
        close(delta, float(pair["delta"]), pair["a"], 0.0051)
        require(float(pair["low95"]) <= delta <= float(pair["high95"]), "Sai khoảng tin cậy")
    return models


def token_f1(prediction: str, reference: str) -> float:
    """F1 trên hai chuỗi đã chuẩn hóa, bảo toàn số lần lặp từ."""
    pred, gold = prediction.split(), reference.split()
    if not pred or not gold:
        return 0.0
    common = (Counter(pred) & Counter(gold)).total()
    return 2 * common / (len(pred) + len(gold))


def verify_relations() -> list[int]:
    """Tách số quan hệ theo ảnh, lượt xuất hiện và liên kết giữa hai phương thức."""
    wiki = config("config/wiki.json")
    audit = config("vision/relations.json")
    stages = audit["funnel"]
    counts = [stages[name] for name in ("evaluated", "same_section", "predicate", "both_regions", "confirmed")]
    require(all(type(n) is int and n >= 0 for n in counts) and counts == sorted(counts, reverse=True),
            "Số lượt quan hệ phải giảm hoặc giữ nguyên sau từng bước")
    require(counts[0] == audit["prefiltered"] + audit["vlm_checked"]
            and counts[-1] <= audit["vlm_checked"] <= counts[-2], "Sai mẫu số xác minh quan hệ")
    require(wiki["relation_supported"] == audit["asserted_links"] >= counts[-1]
            and audit["navigation_links"] + audit["asserted_links"] == wiki["relation_links"],
            "Sai tổng số liên kết")
    require(audit["by_asset"] == wiki["retained"] and counts[0] == audit["by_occurrence"],
            "Nhầm quan hệ theo ảnh với lượt xuất hiện")
    return counts


def rank_breakdown(rows: list[Row]) -> list[Row]:
    """Tách hạng khớp đầu tiên và tính tỷ lệ có điều kiện từ từng lượt gốc."""
    tests = select_runs(rows)
    validation = select_runs(rows, "val")
    output = []
    for name, runs in sorted(tests.items()):
        r1, r5, r10, mrr = (fmean(float(row[k]) for row in runs) for k in METRICS)
        val = fmean(float(row["recall@10"]) for row in validation[name])
        output.append({
            "system": name,
            "runs": str(len(runs)),
            "val_r10": f"{val:.8f}",
            "test_r10": f"{r10:.8f}",
            "first": f"{r1:.8f}",
            "ranks_2_5": f"{r5 - r1:.8f}",
            "ranks_6_10": f"{r10 - r5:.8f}",
            "outside_10": f"{1 - r10:.8f}",
            "first_given_hit": f"{r1 / r10:.8f}" if r10 else "",
            "mrr_given_hit": f"{mrr / r10:.8f}" if r10 else "",
        })
    return output


def verify_depth() -> list[Row]:
    """So sánh từng khoảng hạng với bảng công bố, không làm tròn trước khi chia."""
    actual = rank_breakdown(records("retrieval/all_runs.csv"))
    require(actual == records("vision/rank_depth.csv"), "Sai phân rã thứ hạng")
    return actual


def verify_files() -> None:
    """Đòi hỏi đủ tệp công bố và đối chiếu những bảng giữ nguyên byte gốc."""
    manifest = config("sha256.json")
    required = {"report.pdf", "latex/main.tex", "latex/references.bib", "sources.json", "config/retrieval.json",
                "config/generation.json", "vqa/models.csv", "retrieval/summary.csv",
                "retrieval/all_runs.csv", "vqa/report_ci.csv", "vision/hsv.json", "vision/ranking.csv", "vision/rank_depth.csv", "vision/relations.json"}
    actual = {
        p.relative_to(RESULTS).as_posix()
        for p in RESULTS.rglob("*")
        if p.is_file() and p.suffix in {".json", ".csv", ".svg", ".pdf", ".tex", ".bib", ".jpeg"}
        and p != RESULTS / "sha256.json"
    }
    require(required <= actual == manifest.keys(), "Danh sách SHA-256 không khớp bộ kết quả")
    for name, expected in manifest.items():
        path = (RESULTS / name).resolve()
        require(path.is_relative_to(RESULTS), f"Sai đường dẫn {name}")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f"SHA-256 lệch tại {name}")
    original = config("sources.json")["sha256"]
    for key in ("all_runs", "cross_paired_ci", "paired_ci", "seed_sd", "summary"):
        source = f"experiment/retrieval/stage1_viwit_{key}.csv"
        require(original[source] == manifest[f"retrieval/{key}.csv"], f"Lệch bảng gốc {key}")
    require(original["vqa/models.csv"] == manifest["vqa/models.csv"], "Bảng VQA thay đổi")


if __name__ == "__main__":
    verify_files()
    verify_depth()
    verify_relations()
    print(f"Vi-WIT · {len(verify_retrieval())} hệ thống, 16 lượt test")
    print(f"VietCultureVQA · {len(verify_answers())} cấu hình, 20.418 câu mỗi cấu hình")
