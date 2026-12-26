# Dữ liệu

[Viet Cultural VQA](DATA-CARD.md) cung cấp gallery ảnh văn hóa và ngữ cảnh cho Basic RAG, sau đó mKG-RAG. [Manifest nguồn](SOURCE-MANIFEST.json), [kiểm kê Hub](SOURCE-FILES.json.gz) và [checksum từng file](VERIFIED-FILES.json.gz) giữ provenance.

Payload gồm 28.520 file, có 28.505 ảnh, đóng thành [25 ZIP shard](BUNDLES.json) dưới 512 MiB/gói. Nhóm đã đối chiếu [kích thước và SHA-256](MIRROR-RECEIPT.json) của cả 25 gói trên kho CS406 và không phát hiện sai lệch.

Có thể chạy [notebook đối chiếu](../notebooks/README.md) bằng các bảng đã lưu. Khi cần ảnh gốc và đã có quyền sử dụng, dùng Git LFS để lấy đủ 25 gói, kiểm mã băm từng gói rồi giải nén vào cùng thư mục ngoài kho mã. Tệp con trỏ LFS không phải dữ liệu nén. Các gói giữ nguyên đường dẫn và byte ảnh, JSON, đồng thời loại mã tải dữ liệu của nguồn.

[Apache-2.0](LICENSE-APACHE-2.0.txt) và [attribution](SOURCE-NOTICE.md) áp dụng cho payload. Có 1.044 file ảnh trùng SHA-256; giữ cùng nhóm checksum khi chia tập. Near-duplicate thị giác, qrels và split retrieval còn cần review. Xem [vai trò dữ liệu](../Documents/DATA.md).

Nhãn hỏi đáp dùng để đối chiếu đáp án trong ứng dụng. Để đánh giá từng ảnh truy xuất, cần thẩm định quan hệ giữa truy vấn và ảnh ứng viên. Xem [kiến trúc](../Documents/ARCHITECTURE.md) và [cách đọc kết quả](../Documents/EXPERIMENTS.md).
