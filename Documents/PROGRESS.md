# Phạm vi đã kiểm chứng

| Thành phần | Kết quả hiện có | Cách đối chiếu |
|---|---|---|
| Ảnh nguồn | 28.505 tệp ảnh, 27.461 mã băm. Biên nhận xác minh đủ 25 gói tại thời điểm chuyển dữ liệu. | [Hồ sơ dữ liệu](../data/DATA-CARD.md) |
| Truy xuất tại máy | Tạo chỉ mục HSV, loại ảnh trùng byte, so thứ hạng Euclid và cosine. | [Chạy nhanh](../README.md#quick-start) · [Kiểm thử](../tests/test_gallery.py) |
| Truy xuất đoạn | Tám cấu hình trên 1.000 truy vấn kiểm thử Vi-WIT. Jina-CLIP v2 đạt 20,80% Recall@10. | [Kết quả](../results/retrieval/summary.csv) |
| Vùng ảnh và quan hệ | 12.357 vùng ảnh, 482 quan hệ sau lọc ở cấp ảnh. | [Wiki1421](../results/config/wiki.json) |
| Ứng dụng hỏi đáp | Chín cấu hình trên 20.418 câu. Đã tách riêng nhóm trùng ảnh với tập huấn luyện. | [Bảng điểm](../results/vqa/models.csv) · [Lát cắt](../results/vqa/graph.json) |

## Phần còn mở

- **Nhãn truy xuất ảnh toàn kho — HOLD.** Cần người thẩm định cặp truy vấn – ảnh và tập đánh giá đã tách nhóm gần trùng. Chưa thể quy đổi điểm truy xuất đoạn thành độ chính xác tìm ảnh.
- **Huấn luyện và suy luận mới — HOLD.** Các số liệu trên thuộc lượt chạy đã lưu. [Đối chiếu trên CPU](../notebooks/README.md) tính lại các bảng từ dữ liệu có sẵn. Việc chạy mô hình mới cần quyền sử dụng dữ liệu, trọng số và tài nguyên riêng.
- **Phạm vi tái sử dụng.** [Biên nhận gói dữ liệu](../data/MIRROR-RECEIPT.json) xác nhận kích thước và SHA-256 lúc chuyển. Quyền từng ảnh và các bản gần trùng vẫn cần kiểm tra.

[Quyết định theo giai đoạn](DECISIONS.md) · [Kiểm tra nền tảng Wiki40](VERIFICATION-STATUS-20261121-R2.md) · [Thiết kế thực nghiệm](EXPERIMENTS.md)
