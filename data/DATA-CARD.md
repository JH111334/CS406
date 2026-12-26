# Viet Cultural VQA — Data card

Dữ liệu cho [truy xuất ảnh văn hóa Việt Nam](../README.md#topic). Hồ sơ này phân biệt tính toàn vẹn của tệp, nhãn hỏi đáp và nhãn liên quan cho từng truy vấn ảnh.

| Trường | Nội dung |
|---|---|
| Nguồn | [Dangindev/viet-cultural-vqa](https://huggingface.co/datasets/Dangindev/viet-cultural-vqa) |
| Ngày đối chiếu nguồn / kiểm byte | 13/10/2026 / 14/10/2026 |
| Revision | [cc8be7959e · mã đầy đủ trong hồ sơ nguồn](SOURCE-MANIFEST.json) |
| License | [Apache-2.0](LICENSE-APACHE-2.0.txt) do tác giả khai báo; [attribution](SOURCE-NOTICE.md). Chưa kiểm độc lập quyền từng ảnh |
| Kiểm kê Hub | 28.523 file; 28.505 ảnh; 12.920.176.643 byte |
| Payload mirror | 28.520 file; 28.505 ảnh; 12.920.147.074 byte; bỏ loader Python, README và .gitattributes |
| Đóng gói | [25 ZIP shard](BUNDLES.json) dưới 512 MiB/gói; tổng 12.924.980.008 byte |
| Integrity | Bản cục bộ khớp nguồn. Cả 25 gói trên kho CS406 đều khớp kích thước và SHA-256 với bản kê. |
| Trùng ảnh chính xác | 27.461 SHA-256 khác nhau; 1.044 file ảnh trùng byte |
| Near-duplicate thị giác | NOT_RUN |
| Review | Codex kiểm nguồn và byte; người review nhãn chưa phân công |
| Vai trò | Kho ảnh văn hóa, câu hỏi, đáp án tham chiếu và tư liệu. Tập hỏi đáp gốc dùng cho đánh giá ứng dụng. |
| Nhãn và tập kiểm thử truy xuất ảnh | HOLD — cần review query–gallery và chia nhóm ảnh/thực thể/nguồn |
| Mirror | UPLOAD_VERIFIED — [biên nhận kiểm tra](MIRROR-RECEIPT.json) |
| Dọn bản tạm | BLOCKED tại thời điểm bàn giao. Biên nhận tải lên không xác nhận việc xóa bản cục bộ. |

Dataset card và bảng split có số ảnh không khớp; dùng [manifest](SOURCE-MANIFEST.json) và [kiểm kê Hub](SOURCE-FILES.json.gz) tại revision đã pin. Số đếm và kiểm checksum không phải kết quả truy xuất.

ZIP giữ nguyên đường dẫn và byte ảnh/JSON; [checksum từng file](VERIFIED-FILES.json.gz) hỗ trợ đối chiếu khi giải nén. Giấy phép MIT của mã nguồn không áp dụng cho dữ liệu.

## Phạm vi đánh giá

Tập hỏi đáp gốc có 94.884 câu huấn luyện, 20.343 câu kiểm định và 20.418 câu kiểm thử. Trong [tập kiểm thử](../results/config/full_test.json), 1.026 câu có ảnh trùng byte với tập huấn luyện. [Bảng đối chiếu](../results/vqa/g1_vs_flat_unseen_breakdown.csv) giữ cả kết quả toàn tập và phần còn lại. Không dùng đáp án kiểm định hay kiểm thử để dựng chỉ mục hoặc đồ thị.

Khi tạo tập đánh giá tìm ảnh, cần gom các ảnh cùng mã băm, rà bản gần trùng và xác minh mức liên quan theo truy vấn. [Phép đo Vi-WIT](../Documents/EXPERIMENTS.md) có kho đoạn tham chiếu riêng. Trạng thái HOLD ở trên chỉ áp dụng cho nhãn và phân tách của bài toán tìm ảnh toàn kho.
