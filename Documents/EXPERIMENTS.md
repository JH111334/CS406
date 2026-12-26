# Đánh giá truy xuất và ứng dụng

[Thiết kế hệ thống](ARCHITECTURE.md) · [Dữ liệu](DATA.md) · [Báo cáo](../results/report.pdf) · [Bảng kết quả](../results/README.md)

## Thứ hạng theo màu

Với truy vấn Tuồng 196, cả hai thước đo đưa Hát Xoan 93 lên trước Tuồng 195. Khoảng cách Euclid lần lượt là 0,1483 và 0,1956. Khoảng cách 1 − cosine lần lượt là 0,4151 và 0,8143. [Sáu ứng viên](../results/vision/ranking.csv) cho thấy độ gần về màu có thể ưu tiên một cảnh sân khấu khác loại hình. [Notebook HSV](../notebooks/01_hsv_ranking.ipynb) tính lại thứ hạng từ số điểm ảnh trong từng ô màu.

## Từ ảnh và câu hỏi đến đoạn tham chiếu

Với một đoạn tham chiếu cho mỗi truy vấn, Recall@K là tỷ lệ truy vấn tìm được đoạn đó ở K hạng đầu. MRR@10 lấy trung bình nghịch đảo hạng của đoạn tham chiếu và gán 0 nếu đoạn đứng sau vị trí thứ mười.

[Thiết lập Vi-WIT](../results/config/retrieval.json) dùng hai truy vấn mỗi lô nhỏ và tích lũy gradient qua tám lô. Mỗi lượt huấn luyện Q1–Q4 có 625 cập nhật. Các seed 17, 42 và 73 đo biến thiên giữa lượt học. [Bảng tổng hợp](../results/retrieval/summary.csv) lấy 16 lượt kiểm thử đầy đủ của tám hệ thống từ [bảng từng lượt](../results/retrieval/all_runs.csv), tách khỏi các lượt kiểm định và chạy thử.

Trên 1.000 truy vấn kiểm thử, Jina-CLIP v2 tìm đúng đoạn ở hạng đầu 65 lần, hạng 2–5 thêm 93 lần và hạng 6–10 thêm 50 lần. Với 792 truy vấn còn lại, sắp xếp lại mười vị trí đầu không thể đưa đoạn tham chiếu lên đầu vì đoạn này đã nằm ngoài danh sách.

- [So sánh Jina với Q3](../results/retrieval/cross_paired_ci.csv) cho chênh lệch Recall@10 là +9,10 điểm phần trăm, khoảng tin cậy 95% từ +6,25 đến +11,89. Hai cấu hình khác nhau cả về tiền huấn luyện và cách ghép ảnh với chữ.
- [So sánh Q3 với Q2](../results/retrieval/paired_ci.csv) cho chênh lệch +0,07 điểm phần trăm, khoảng từ −0,73 đến +0,84. Hiệu ứng của nhánh PhoBERT còn bất định. Khoảng tin cậy ghép cặp theo 829 nhóm truy vấn đo nguồn biến thiên khác với [độ lệch chuẩn giữa các seed](../results/retrieval/seed_sd.csv).

## Tác động của tư liệu lên câu trả lời

[Bảng chín cấu hình](../results/vqa/models.csv) dùng cùng 20.418 câu kiểm thử. G1 đạt 47,73% Token F1 khi nhận ảnh và câu hỏi. Sau khi thêm tài liệu trực tiếp, điểm còn 41,45%. V6-RAFT học cùng tư liệu đạt 47,72%. Để hiểu hai mức điểm gần nhau, [phân tích theo câu](../results/vqa/cases.json) tách các lần sửa đúng khỏi các lần đánh mất đáp án đúng. Thay đổi đồng thời trọng số và nguồn tư liệu khiến phép so sánh này chỉ có ý nghĩa ở cấp hệ thống.

## Đánh giá ảnh toàn kho còn chờ nhãn

Cần cố định tập truy vấn, kho ảnh, nhóm ảnh gần trùng và nhãn liên quan theo từng truy vấn trước khi so sánh truy xuất cơ bản với mở rộng đồ thị. Giữ cùng bộ mã hóa và ngân sách bằng chứng khi thay một thành phần. Báo tỷ lệ ứng viên đã thẩm định, quy tắc cho ảnh chưa chấm, Recall@K và MRR. Chỉ dùng nDCG@K khi nhãn có nhiều mức liên quan. Kết quả Vi-WIT và điểm hỏi đáp không thay thế phép đo này.
