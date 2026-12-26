# CS406 · Năm phép đối chiếu

Chạy từng notebook từ đầu bằng Python 3.12. Các ô đọc [bảng và cấu hình](../results/README.md) bằng thư viện chuẩn. Mỗi ví dụ cuối bài có giá trị kỳ vọng cố định để phát hiện sai lệch khi thay dữ liệu hoặc sửa công thức.

| Câu hỏi | Nguồn |
|---|---|
| [01 · Hai độ đo bất đồng ở đâu?](01_hsv_ranking.ipynb) | [vision/ranking.csv](../results/vision/ranking.csv) |
| [02 · Giá trị của năm hạng cuối](02_viwit_retrieval.ipynb) | [retrieval/summary.csv](../results/retrieval/summary.csv) · [vision/rank_depth.csv](../results/vision/rank_depth.csv) |
| [03 · Khi nào thứ hạng đảo chiều?](03_wiki1421_evidence.ipynb) | [config/full_test.json](../results/config/full_test.json) · [vision/relations.json](../results/vision/relations.json) |
| [04 · Lô cuối giữ bao nhiêu mẫu?](04_lora_training.ipynb) | [config/train.json](../results/config/train.json) |
| [05 · Cùng chủ thể, khác hướng sai](05_vqa_errors.ipynb) | [vqa/cases.json](../results/vqa/cases.json) |

Thứ hạng A và B trong ví dụ RRF là giả định. Các phép kiểm còn lại dùng số liệu lưu trong repo. Chúng phục vụ kiểm thử hồi quy, không bổ sung nhãn liên quan cho tập ảnh.

[Kiểm tra dữ liệu](review.py) · [Kiểm thử sai lệch](test_review.py) · [Báo cáo](../results/report.pdf)
