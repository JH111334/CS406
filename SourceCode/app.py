"""Xem kết quả CS406 ngoại tuyến từ chỉ mục đã tạo."""
import csv
import json
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from SourceCode.gallery import load, retrieve  # noqa: E402

st.set_page_config(page_title="CS406 · Tìm ảnh", layout="wide")
st.title("Tìm ảnh theo màu")
gallery, study = st.tabs(["Kho ảnh", "Truy xuất đoạn văn"])
with study:
    st.caption("Vi-WIT-M2KR · 1.000 truy vấn, 50.000 đoạn văn. Các điểm này chỉ áp dụng cho văn bản.")
    with (ROOT / "experiment/retrieval/stage1_viwit_summary.csv").open(encoding="utf-8-sig") as stream:
        st.table([{"Bộ mã hóa": r["system"], "Recall@10": f"{float(r['recall@10']):.2%}",
                   "MRR@10": r["mrr@10"]} for r in csv.DictReader(stream)])
with gallery:
    try:
        folder = Path(os.environ["CS406_IMAGES"])
        index = Path(os.environ["CS406_INDEX"])
        engine, files = load(folder, index)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        st.warning(f"Chưa đọc được chỉ mục CS406. {exc}")
        st.stop()
    options: list[str] = list(files)
    key = st.selectbox("Ảnh truy vấn", options, format_func=files.__getitem__)
    if key is None:
        st.stop()
    metric = st.radio("Khoảng cách", ["euclidean", "cosine"], horizontal=True)
    k = int(st.number_input("Số ảnh", 1, min(12, len(files)-1), min(3, len(files)-1)))
    packet = retrieve(engine, files, key, metric, k)
    left, right = st.columns([1, 2])
    left.image(str(folder / files[key]), caption=files[key])
    for i, hit in enumerate(packet["retrieved_evidence"]):
        if i % 3 == 0:
            cols = right.columns(3)
        cols[i % 3].image(str(folder / hit["image_path"]),
                          caption=f"{hit['rank']}. {hit['image_path']} · d = {hit['distance']:.4f}")
    st.caption(f"HSV 512 · L1 · {len(files)} ảnh · SHA-256 {key}")
    st.download_button("Tải kết quả", json.dumps(packet, ensure_ascii=False), "cs406.json")
