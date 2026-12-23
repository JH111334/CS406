# Tiến độ chung

Cập nhật ngày 15/10/2026 theo [quyết định](DECISIONS.md). Tiến độ dưới đây chỉ ghi phần nhóm đã kiểm.

| Việc | Trạng thái | Bước tiếp theo |
|---|---|---|
| Đề tài; Basic RAG → mKG-RAG | CS406: retrieval ảnh | Khóa qrels và split retrieval |
| Payload | 28.520 file, 28.505 ảnh; local checksum khớp nguồn | Giữ provenance và license |
| Mirror Git LFS | UPLOAD_VERIFIED; [25 ZIP shard](../data/BUNDLES.json), 12.924.980.008 byte/repo; full remote SHA-256/size khớp bản gốc | Dùng [receipt](../data/MIRROR-RECEIPT.json) khi đối chiếu |
| Dọn dữ liệu tạm | BLOCKED — chưa xóa; checkout chỉ giữ LFS pointers | Hoàn tất cleanup |
| Trùng ảnh | 1.044 file trùng SHA-256; 27.461 checksum ảnh khác nhau | Group split theo SHA; near-duplicate thị giác NOT_RUN |
| Nhóm ba người | JH111334, khanghl, choeee766 | Chia việc trong issue |
| Nền tảng tiền xử lý | [Kiểm thử offline trên nhánh Khang](Foundation/README.md) | Review đầu ra trước tích hợp downstream |
| Qrels / split retrieval | HOLD | Review query–gallery và leakage |
| Baseline / development / benchmark | Chưa chạy; model/compute HOLD | Chốt dữ liệu và cách chấm |

[Data card](../data/DATA-CARD.md) giữ chi tiết. Kiểm checksum chứng minh byte khớp nguồn và hai remote; chưa chứng minh retrieval quality.

14/10: CS406 chỉ truy xuất ảnh. Không đưa đáp án validation/test vào chỉ mục hay đồ thị. Qrels, model và compute còn HOLD.


15/10/2026 — PUBLISH-ISOLATION-005: [thiết kế CS406](Pipelines/CS406-PIPELINE.pdf) nằm trong Documents/Pipelines. Bảo toàn lịch sử Git, quyền dữ liệu, biên nhận và các gate HOLD.


15/10 — SHARED-LAYOUT-006: [README](../README.md) là điểm vào chung cho đề tài, tài liệu và thành viên; PDF CS406 trở lại root. Notices chuyển vào Documents; Reference và khung triển khai tách đúng vai trò, chỉ dùng `.gitkeep`. Cấu trúc chưa là hệ thống chạy hoặc benchmark; toàn bộ gate dữ liệu/model/compute giữ nguyên.

09/11/2026 — [Nền tảng CS406](Foundation/README.md) có code, kiểm thử offline, hợp đồng dữ liệu và báo cáo. Phần downstream tiếp tục theo phân công nhóm.
