# Từ tín hiệu ảnh đến bằng chứng

[Truy xuất ảnh tại máy](../README.md#quick-start) và [đánh giá bộ mã hóa](EXPERIMENTS.md) dùng hai loại ứng viên. Ứng dụng HSV tìm **ảnh** trong thư mục người dùng. Vi-WIT xếp hạng **đoạn văn** cho một cặp ảnh và câu hỏi. Phần hỏi đáp đo tác động của tư liệu sau truy xuất.

## Chỉ mục ảnh tại máy

| Bước | Thành phần | Điều kiện kiểm tra |
|---|---|---|
| Định danh | [gallery.build](../SourceCode/gallery.py) | Một đường dẫn tương đối cho mỗi SHA-256. Cần ít nhất hai ảnh khác byte. |
| Mã hóa | [extract_hsv_histogram](../SourceCode/features/extract_histogram.py) | Đọc khung đầu, chỉnh hướng EXIF, chuyển RGB sang HSV. Chia mỗi kênh thành tám khoảng, chuẩn hóa L1 để 512 ô có tổng bằng một. |
| Lưu và đọc | [Chỉ mục đặc trưng](../SourceCode/features/build_index.py) | Ma trận và danh sách định danh giữ cùng thứ tự. Khi nạp, kiểm mã băm, kích thước, giá trị hữu hạn và ảnh nguồn theo `manifest.json`. |
| Tìm kiếm | [ImageSearchEngine](../SourceCode/retrieval/search_engine.py) | Sắp tăng dần theo Euclid hoặc 1 − cosine. Khi khoảng cách bằng nhau, giữ thứ tự chỉ mục. |
| Trả kết quả | [Đóng gói bằng chứng](../SourceCode/evidence/evidence_packager.py) | Loại chính ảnh truy vấn trước khi đánh lại hạng. Gói kết quả chứa mã ảnh, đường dẫn, khoảng cách và điểm tương đồng. |

Điểm hiển thị bằng giá trị lớn hơn giữa 0 và một trừ khoảng cách. Thứ hạng dựa trên khoảng cách trước khi làm tròn. Vì histogram toàn ảnh không giữ vị trí, hoán vị các điểm ảnh có thể phá vỡ bố cục mà vẫn giữ nguyên vector.

[Ứng dụng Streamlit](../SourceCode/app.py) đọc kho ảnh và chỉ mục này. [Bản trình chiếu](Demo%20UI/README.md) có thêm chỉ mục SigLIP và tư liệu đóng gói riêng. Hai giao diện cần đầu vào khác nhau.

## Nhánh học sâu

Trên [Vi-WIT](../results/config/retrieval.json), Jina-CLIP v2 kết hợp vector ảnh và chữ sau mã hóa. Vi-QM cho phép 32 truy vấn học được đọc đặc trưng vùng qua Q-Former. Nhánh Vintern cập nhật trọng số LoRA rồi chiếu về không gian truy xuất. Ba thiết kế được đối chiếu trên cùng kho 50.000 đoạn.

Ở [Wiki1421](../results/config/wiki.json), GroundingDINO xác định vùng, Qwen2.5-VL đề xuất quan hệ và SigLIP biểu diễn vùng ảnh. Tín hiệu thực thể giúp chọn đối tượng. Tín hiệu quan hệ giúp xác định đoạn mô tả thuộc tính hoặc hành động. Bước mở rộng giữ giới hạn [20 đơn vị, 10 bài, 15 nút và 10 quan hệ](../results/config/stage2.json). Liên kết dùng để điều hướng vẫn cần đối chiếu với đoạn nguồn trước khi làm căn cứ trả lời.

[Notebook](../notebooks/README.md) và [bảng kết quả](../results/README.md) cho phép kiểm tra lại các phép tổng hợp từ lượt chạy đã lưu. [Thiết kế ban đầu](Pipelines/CS406-PIPELINE.pdf) và [đặc tả tháng 11](Reports/PIPELINE-SPECIFICATION.md) lưu các phương án ở thời điểm thiết kế. Khi đối chiếu hành vi hiện tại, dùng các module và cấu hình liên kết ở trên.

## Kiểm tra chiều phụ thuộc

[Hợp đồng phân tầng](arch-layers.json) cho phép mỗi mô-đun nhập mô-đun cùng tầng hoặc có `rank` thấp hơn. Tên mô-đun ứng với đường dẫn tính từ gốc repo. Tệp `__init__.py` nhận tên của gói.

[Gallery](../SourceCode/gallery.py) phối hợp đặc trưng HSV, truy xuất và đóng gói bằng chứng. Các mô-đun tính đặc trưng có thể dùng hàm chuẩn hóa nhưng không được gọi ngược vào gallery hoặc ứng dụng. Giao diện độc lập có gốc import riêng trong `SourceCode/demo_ui/src`.

[Trình kiểm tra](../scripts/check_architecture.py) dùng thư viện chuẩn Python để phân tích import tĩnh, kể cả trong thân hàm. Mỗi mô-đun thuộc đúng một tầng. Danh sách `import_roots` mô tả thứ tự tìm tên ngắn trong từng gói. Số cặp phụ thuộc phân biệt có thể khác số câu lệnh import. Lệnh nạp mã động không thuộc phạm vi kiểm tra.

Từ thư mục gốc, chạy `python scripts/check_architecture.py` và [bộ kiểm thử](../tests/test_architecture.py) để kiểm tra trên bản clone mới. Với môi trường có `arch-check`, chạy `python scripts/check_architecture.py --install` sau khi nhận hoặc sửa hợp đồng. Lệnh này đồng bộ riêng `.agents/arch-layers.json` trên máy. Sau đó chạy `arch-check --path . --strict` qua CLI cục bộ. Nếu bản cục bộ đã cũ, kiểm thử sẽ báo sai lệch.
