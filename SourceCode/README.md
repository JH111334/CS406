# CS406 · Luồng xử lý

| Bước | Mô-đun | Kết quả |
|---|---|---|
| Chuẩn hóa ảnh | [Định danh](preprocessing/gallery_identity.py) và [danh mục](gallery.py) | Ánh xạ ảnh với bản ghi trong kho |
| Mô tả màu | [Histogram HSV](features/extract_histogram.py) và [lập chỉ mục](features/build_index.py) | Vector màu dùng để so khớp |
| Truy xuất | [Xếp hạng](retrieval/search_engine.py) và [không gian thực thể](retrieval/entity_space.py) | Danh sách ứng viên |
| Tập hợp bằng chứng | [Thực thể](preprocessing/vqa_entity_pipeline.py) và [đóng gói](evidence/evidence_packager.py) | Ngữ cảnh cho câu hỏi |

[Ví dụ HSV](../notebooks/01_hsv_ranking.ipynb) so sánh ảnh trong kho nhỏ. [Thí nghiệm Vi-WIT](../notebooks/02_viwit_retrieval.ipynb) đo thứ hạng đoạn văn trên tập truy vấn độc lập. Hai phép đo có đối tượng xếp hạng khác nhau.

[Ứng dụng](app.py) · [Giao diện độc lập](demo_ui/README.md) · [Cấu hình thực nghiệm](../results/config/README.md)
