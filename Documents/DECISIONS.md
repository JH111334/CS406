# Quyết định chung

## Phạm vi hiện hành

[Ứng dụng](ARCHITECTURE.md) trả ảnh xếp hạng và bằng chứng. Phần học sâu có [kết quả truy xuất đoạn và hỏi đáp](EXPERIMENTS.md) để kiểm tra vai trò của ảnh. Chưa có nhãn liên quan được thẩm định cho toàn kho ảnh. [Tiến độ](PROGRESS.md) ghi rõ phép đo đã hoàn thành và phần còn chờ.

Kho đã có mã nguồn, kiểm thử, notebook, cấu hình và kết quả. Giới hạn chỉ lưu tài liệu của TEAM-DOCS-DATA-002 và khung thư mục trống của SHARED-LAYOUT-006 thuộc giai đoạn khởi tạo. [Quy trình cộng tác](COLLABORATION.md) quy định cách bàn giao hiện nay.

## Nhật ký quyết định

Các mốc dưới đây giữ bối cảnh tại thời điểm chốt từng quyết định.

- 13/10/2026 — `MKG-RAG-20261013`: chọn mKG-RAG làm hướng phát triển chung. Mô tả VQA ban đầu được cập nhật bởi quyết định tiếp theo.
- 13/10/2026 — `TEAM-BOUNDARY-001`: repo private, phần nhóm viết dùng MIT; Documents phẳng được viết riêng, không nhập vault hoặc Git history cá nhân.
- 13/10/2026 — `CULTURE-RETRIEVAL-002` (phân vai thay bởi COURSE-OUTPUT-003, kế tiếp `MKG-RAG-20261013`): chốt truy xuất ảnh văn hóa Việt Nam với [Viet Cultural VQA](../data/DATA-CARD.md). Làm RAG cơ bản trước, mKG-RAG sau; VQA là nguồn dữ liệu cần điều chỉnh, chưa có qrels truy xuất được xác nhận.
- 13/10/2026 — `TEAM-DOCS-DATA-002` (cập nhật `TEAM-BOUNDARY-001`): repo chung chỉ chứa tài liệu và dữ liệu được phép chia sẻ, không có mã nguồn, tests, scripts, CI hoặc runtime scaffold. Việc tải, dùng Git LFS và xóa bản local phải có kiểm chứng trước khi hoàn tất.

Đổi dữ liệu, split, phương pháp hoặc phép đánh giá cần ghi lý do và ảnh hưởng, rồi cập nhật các file liên quan. Giữ quyết định cũ để đọc được lịch sử.

Cập nhật 14/10/2026: payload 28.520 file, gồm 28.505 ảnh, đóng 25 ZIP shard. Nhóm đã upload và kiểm toàn bộ byte remote bằng SHA-256/size, 0 mismatch (UPLOAD_VERIFIED); xem [receipt](../data/MIRROR-RECEIPT.json). Dọn bản dữ liệu tạm còn BLOCKED, chưa xóa. Qrels/model/compute còn HOLD.

14/10/2026 — COURSE-OUTPUT-003: CS406 chỉ truy xuất ảnh. Dùng Basic RAG làm baseline trước mKG-RAG. Qrels, model và compute còn HOLD.

15/10/2026 — PUBLISH-LAYOUT-004: PDF chuyển sang Documents/Pipelines, thành viên vào Documents và CONTRIBUTING vào .github. Thay thế ngoại lệ PDF root của COURSE-OUTPUT-003; giữ lịch sử. Guidance agent chuẩn ở COLLABORATION; global host đọc theo nhu cầu. AGENTS root chỉ áp dụng migration cho repo chung, không workspace cá nhân. Native verification ghi trong audit local; chưa tuyên bố Antigravity GUI parity.

15/10/2026 — PUBLISH-ISOLATION-005: [thiết kế CS406](Pipelines/CS406-PIPELINE.pdf) nằm trong Documents/Pipelines. Bảo toàn lịch sử Git, quyền dữ liệu, biên nhận và các gate HOLD.


15/10/2026 — SHARED-LAYOUT-006 (thay bố trí của PUBLISH-LAYOUT-004/005): lưu [PDF CS406](Pipelines/CS406-PIPELINE.pdf) trong Documents/Pipelines; chuyển notices vào Documents. Gộp Documents/README, TOPIC và Thành viên vào [README chung](../README.md), cập nhật mọi reader/link rồi bỏ ba bản riêng. Documents giữ kỹ thuật/định hướng/quyết định/trạng thái; Reference tách riêng cho nguồn bên ngoài. Cho phép khung SourceCode/configs/data/Reference/Reports/Receipts/scripts/tests chỉ có `.gitkeep`; đây là ngoại lệ scaffold cho TEAM-DOCS-DATA-002, chưa mở implementation/model/compute. Root AGENTS vẫn không có; LFS/license/attribution/mirror receipts giữ nguyên.

09/11/2026 — FOUNDATION-KHANG-007: mở phạm vi bàn giao [module nền tảng và bộ kiểm thử](Foundation/README.md) trên nhánh `Khang`. Quyết định giới hạn ở phần tiền xử lý được giao. Các gate cho dữ liệu, model và compute tiếp tục áp dụng.
