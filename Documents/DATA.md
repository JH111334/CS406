# Đơn vị dữ liệu và phạm vi đánh giá

| Nguồn | Đơn vị được đếm | Vai trò |
|---|---|---|
| [Viet Cultural VQA](../data/DATA-CARD.md) | 28.505 tệp ảnh, 27.461 mã băm khác nhau | Ảnh văn hóa và câu hỏi. Đáp án dùng để chấm hỏi đáp. |
| [Mẫu HSV](../results/vision/hsv.json) | Bảy ảnh, sáu ứng viên sau khi loại ảnh truy vấn | Phân tích sai khác thứ hạng theo màu. |
| [Vi-WIT-M2KR](../results/config/retrieval.json) | 10.000 truy vấn huấn luyện, 1.000 kiểm định, 1.000 kiểm thử | Tìm đoạn tham chiếu trong 50.000 đoạn. |
| [Wiki1421](../results/config/wiki.json) | 1.421 bài, 15.006 đoạn dựng đồ thị, 34.977 đơn vị tìm kiếm | Liên kết thực thể và quan hệ với ngữ cảnh có thể truy nguyên. |

## Ảnh, vùng và lần xuất hiện

[Định danh ảnh](Foundation/README.md) giữ liên hệ giữa một tài nguyên và mọi vị trí của nó trong tài liệu. Vì một ảnh có thể xuất hiện ở nhiều mục, cùng một quan hệ trên ảnh có thể được đối chiếu với nhiều đoạn văn. Ví dụ, 482 quan hệ đã lọc ở cấp ảnh tương ứng với 581 lượt xét trong ngữ cảnh. [Báo cáo](../results/report.pdf) phân biệt số lượt xét, số vùng được xác minh và số liên kết tạo thành.

## Phân tách và rò rỉ nhãn

Vi-WIT gom truy vấn theo bài hoặc mã băm ảnh trước khi chia tập. Tập kiểm thử có 829 nhóm. Một đoạn khác cũng chứa thông tin đúng vẫn có thể thiếu trong tập tham chiếu.

[Đánh giá hỏi đáp](../results/config/full_test.json) giữ nguyên 20.418 câu kiểm thử, gắn với 4.284 tệp ảnh thuộc 4.263 nhóm theo mã băm. Trong đó 1.026 câu gắn với ảnh trùng byte với tập huấn luyện. [Phân tích riêng](../results/vqa/g1_vs_flat_unseen_breakdown.csv) đối chiếu nhóm này với 19.392 câu còn lại. Khác mã băm vẫn có thể là hai bản nén hoặc cắt từ cùng ảnh.

[Danh mục thực thể](../SourceCode/preprocessing/vqa_entity_pipeline.py) phục vụ rà soát từ vựng. Không đưa đáp án kiểm định hoặc kiểm thử vào chỉ mục, đồ thị hay quá trình chọn tham số. Khi đánh giá tìm ảnh trên toàn kho, cần nhóm thêm ảnh gần trùng và thẩm định riêng các cặp truy vấn – ảnh liên quan.
