# Báo cáo kiểm chứng tích hợp CS406 ngày 21/11/2026

Phạm vi là truy xuất ảnh văn hóa và hợp đồng CS406 nhận bundle từ DS201. Tiền đề là [nền tảng gallery](Foundation/README.md), [data card](../data/DATA-CARD.md) và [báo cáo dữ liệu bên DS201](https://github.com/JH111334/DS201/blob/main/Documents/VERIFICATION-20261121.md).

## Luồng đã chạy

- Phát lại gallery trên bundle DS201 byte_verified của 40 bài. Manifest SHA-256 là 5eddb718178cca3ab4ce89d4610d5f2f750db35c485cbcc2ca2ffaa39e54612c. Kiểm byte và nguồn của 475 ảnh / 496 liên kết. Giữ lineage tới bundle và 1.449 dòng HOLD. Đối chiếu telemetry theo số lượng đầu vào, gồm 7 MPO, 6 EXIF xoay và 8 RGB derivative. Bundle metadata_only bị từ chối.
- Chạy HSV fail-fast trên 40 ảnh phân tầng theo định dạng và ngoại lệ. Phủ cả 7 MPO, 6 EXIF xoay, 2 WEBP và các ảnh lớn trong cohort. Vector ra hữu hạn và tổng histogram gần 1. Features và row IDs qua vòng lưu/đọc. Với mỗi vector, kiểm hai chu kỳ Euclidean → Cosine → Euclidean. Metric sai bị chặn thay vì tự dùng Euclidean.
- Kiểm SQLite → search → Evidence Packet trên hai ảnh fixture. Tamper catalog bị chặn. Nhãn hỏi–đáp có trong SQLite của fixture được loại khỏi Evidence Packet. Trường vqa_context vẫn tồn tại để giữ schema, giá trị rỗng. OpenCV báo không đọc được đường dẫn Windows có dấu trong fixture, Pillow fallback giải mã thành công và test đạt.
- Bộ unit test 15/15, [kiểm định sau nối đường dẫn](../scripts/verify_system_paths_integrity.py) đạt 13/13. Báo cáo chạy độc lập cs406-40-audit.json có SHA-256 e24629617470d261f6d1ebd7afb7191aab92a8828d817e28c3dfe911a2ed2067.

## Illumination và gate

| Nhóm bao phủ | Bằng chứng |
|---|---|
| EXERCISED_PASS | Toàn bộ ảnh của gallery mẫu qua kiểm checksum/đường dẫn; cohort 40 ảnh cho HSV, vòng lưu/đọc index, chuyển metric hai chu kỳ, chặn metadata-only và tamper, chặn nhãn QA từ SQLite ra packet. |
| STATIC_READ_ONLY | Hợp đồng dữ liệu, scope retrieval và biên nhận DS201 cho 5.032 tệp ảnh mới. |
| UNSCANNED_OR_SKIPPED_BRANCHES | Gallery/index cho 1.381 bài bổ sung, dense encoder và tokenizer đích, near-duplicate, qrels và benchmark Recall@K/MRR/nDCG. |

- **P0.** Phần ảnh mới đã qua đối chiếu byte bên DS201. Mở rộng gallery sau khi upstream bàn giao canonical section/block cùng revision và áp gate quyền. Đáp án A2 không tham gia output retrieval.
- **P1.** B1 chưa có bằng chứng đủ cho SigLIP/SigLIP2 trên 16 ảnh/32 đoạn kèm resume, vectors, row IDs và ranking. HSV kiểm tính toàn vẹn tuyến CPU. Kết quả Qwen của DS201 nằm trong báo cáo DS201.
