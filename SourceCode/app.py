"""Ung dung minh hoa truy xuat anh va dong goi bang chung van hoa (Streamlit).

Tich hop cong cu tim kiem anh theo dac trung mau HSV 512 chieu, tra cuu metadata
tu co so du lieu SQLite va dong goi Evidence Packet cho mo hinh Q&A downstream.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "SourceCode"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from features.extract_histogram import extract_hsv_histogram
from retrieval.search_engine import ImageSearchEngine
from evidence.evidence_packager import package_retrieval_evidence


def main() -> None:
    st.set_page_config(page_title="CS406 Visual Retrieval", layout="wide")
    st.title("CS406 — Hệ Thống Truy Xuất Ảnh Tương Đồng & Đóng Gói Bằng Chứng Văn Hóa")
    st.caption("Kiến trúc phân tầng: Baseline HSV 512D + Evidence Packager cho mô hình VLM Q&A")

    st.sidebar.header("Cấu Hình Truy Vấn")
    top_k = st.sidebar.slider("Số lượng ảnh Top-K:", min_value=1, max_value=20, value=5)
    metric = st.sidebar.selectbox("Độ đo khoảng cách:", ["euclidean", "cosine"])

    uploaded_file = st.sidebar.file_uploader("Tải ảnh truy vấn (RGB):", type=["jpg", "jpeg", "png", "webp"])

    col1, col2 = st.columns([1, 2])

    with col1:
        st.subheader("1. Ảnh Truy Vấn (Query Image)")
        if uploaded_file is not None:
            query_img = Image.open(uploaded_file).convert("RGB")
            st.image(query_img, caption="Ảnh truy vấn đầu vào", use_container_width=True)

            # Trich xuat dac trung HSV 512D
            query_vec = extract_hsv_histogram(query_img)
            st.success(f"Đã trích xuất vector đặc trưng HSV {len(query_vec)} chiều.")
        else:
            st.info("Vui lòng tải lên ảnh truy vấn từ thanh bên trái.")
            query_vec = None

    with col2:
        st.subheader("2. Kết Quả Truy Xuất (Top-K Matches)")
        if query_vec is not None:
            # Demo minh hoa hoac goi search engine thuc te khi co index
            st.write(f"Đang hiển thị {top_k} kết quả xếp hạng gần nhất theo khoảng cách {metric}:")

            # Mock vi du khi chua nap file features.npy thuc
            mock_results = [
                {
                    "rank": i + 1,
                    "item_id": f"img_cultural_{i+1:04d}",
                    "distance": round(0.12 * (i + 1), 4),
                    "similarity_score": round(max(0.0, 1.0 - 0.12 * (i + 1)), 4),
                    "metadata": {
                        "category": "Di tích & Danh thắng",
                        "question_1": "Địa điểm văn hóa trong hình là gì?",
                        "answer_1": "Chùa Một Cột, Hà Nội",
                        "question_2": "Kiến trúc này được xây dựng vào triều đại nào?",
                        "answer_2": "Triều Lý (năm 1049)",
                        "entities": ["Chùa Một Cột", "Hà Nội", "Nhà Lý"],
                        "image_path": f"data/images/img_{i+1:04d}.jpg",
                    },
                }
                for i in range(top_k)
            ]

            for item in mock_results:
                with st.expander(f"Rank #{item['rank']} — ID: {item['item_id']} (Score: {item['similarity_score']})"):
                    st.write(f"**Danh mục:** {item['metadata']['category']}")
                    st.write(f"**Thực thể:** {', '.join(item['metadata']['entities'])}")
                    st.write(f"**VQA Q1:** {item['metadata']['question_1']} → *{item['metadata']['answer_1']}*")
                    st.write(f"**VQA Q2:** {item['metadata']['question_2']} → *{item['metadata']['answer_2']}*")

            st.subheader("3. Gói Bằng Chứng (Evidence Packet JSON)")
            packet = package_retrieval_evidence(
                query_id="user_query_session",
                query_text="Truy vấn hình ảnh văn hóa",
                retrieved_items=mock_results,
                top_k=top_k,
            )
            st.json(packet)
            st.download_button(
                label="Tải xuống Evidence Packet JSON",
                data=json.dumps(packet, ensure_ascii=False, indent=2),
                file_name="evidence_packet.json",
                mime="application/json",
            )


if __name__ == "__main__":
    main()
