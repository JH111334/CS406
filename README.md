# CS406 · Truy xuất ảnh văn hóa Việt Nam

**Xử lý ảnh và ứng dụng** · Hoàng Nguyễn Minh Khang, Huỳnh Lâm Bảo Khang, Phạm Ngọc Minh

[Chạy nhanh](#quick-start) · [Notebook](#notebooks) · [Ví dụ đối chiếu](notebooks/README.md) · [Kết quả](results/README.md) · [Báo cáo PDF](results/report.pdf) · [LaTeX](results/latex/main.tex) · [Cấu hình](results/config/README.md) · [Mã nguồn](SourceCode/README.md)

<a id="topic"></a>

## Bài toán

Truy xuất ảnh văn hóa đòi hỏi phân biệt các chủ thể có màu sắc và bố cục gần nhau. Hệ thống khai thác hai nguồn thông tin từ ảnh và câu hỏi để tìm đoạn tư liệu phù hợp, sau đó đánh giá mức độ hỗ trợ của tư liệu đối với câu trả lời.

Trên **1.000 truy vấn ảnh và câu hỏi**, Jina-CLIP v2 đưa đoạn tham chiếu vào mười hạng đầu **208 lần**. Phép đo này đánh giá truy xuất đoạn văn. Ví dụ bảy ảnh dùng để quan sát thứ hạng theo màu, chưa có nhãn liên quan để tính Recall trên toàn kho ảnh.

[![Recall của tám bộ truy xuất trên Vi-WIT](results/overview.svg)](results/retrieval/summary.csv)

<a id="quick-start"></a>

## Chạy nhanh trên CPU

Tại thư mục gốc, Python 3.12 kiểm tra SHA-256 và tính lại bảng tổng hợp bằng thư viện chuẩn. Có thể đọc trực tiếp các ô kết quả trong notebook trên GitHub.

```bash
python -B notebooks/review.py
python -B -m unittest discover -s notebooks
```

Với kho ảnh riêng, đặt ít nhất hai ảnh khác byte vào thư mục `photos`. Lệnh sau tạo chỉ mục HSV và mở ứng dụng Streamlit bằng PowerShell.

```powershell
python -m pip install -r requirements-gallery.txt
python -B -m unittest discover -s tests
$env:CS406_IMAGES = "photos"
$env:CS406_INDEX = "local-index"
python -m SourceCode.gallery photos local-index
python -m streamlit run SourceCode/app.py
```

<a id="notebooks"></a>

## Từ ảnh đến kết quả

| Thí nghiệm | Notebook | Kết quả hoặc cấu hình |
|---|---|---|
| Kho ảnh | [Histogram HSV](notebooks/01_hsv_ranking.ipynb) | [Thứ hạng của sáu ảnh](results/vision/ranking.csv) |
| Vi-WIT | [Bộ mã hóa và mẫu âm](notebooks/02_viwit_retrieval.ipynb) | [8 hệ thống, 16 lượt test](results/retrieval/summary.csv) |
| Wiki1421 | [Vùng ảnh, thực thể và RRF](notebooks/03_wiki1421_evidence.ipynb) | [Ngưỡng và ngân sách đồ thị](results/config/stage2.json) |
| LoRA | [Lịch học và đường loss](notebooks/04_lora_training.ipynb) | [127 bước học tiếp từ G1](results/config/train.json) |
| VietCultureVQA | [Phân tích lỗi theo nhóm](notebooks/05_vqa_errors.ipynb) | [9 cấu hình, 20.418 câu](results/vqa/models.csv) |

<a id="architecture"></a>

## Kiến trúc hệ thống

```text
Ảnh gốc → kiểm SHA-256 → khung đầu, EXIF, RGB
                         ├─ HSV → chỉ mục 512 ô → ảnh gần nhất
                         └─ Bộ mã hóa + câu hỏi → xếp hạng đoạn
Ảnh tư liệu → vùng và quan hệ → đoạn nguồn → chọn bằng chứng
Ảnh truy vấn + câu hỏi + bằng chứng → kiểm tra đáp án
```

Đường HSV chạy tại máy. Các đường học sâu bên dưới được phân tích từ kết quả đã lưu. Đầu ra chính của truy xuất ảnh là mã ảnh, thứ hạng, khoảng cách và nguồn. Đáp án ở cuối dùng để khảo sát tác động của tư liệu trong ứng dụng.

## Cơ chế xếp hạng

| Thành phần | Phép biến đổi | Điều cần kiểm tra |
|---|---|---|
| [Histogram](SourceCode/features/extract_histogram.py) | Mỗi kênh HSV chia tám khoảng, chuẩn hóa L1 | Tổng 512 ô bằng 1. Màu giữ nguyên khi hoán vị điểm ảnh. |
| [Tìm ảnh](SourceCode/retrieval/search_engine.py) | Xếp theo Euclid hoặc 1 − cosine, loại ảnh trùng byte | Cả hai thước đo đều đưa Hát Xoan lên đầu. |
| [Jina, Vi-QM, Vintern](results/config/retrieval.json) | Jina cộng hai vector 1.024 chiều. Vi-QM đọc vùng bằng 32 truy vấn. Vintern học LoRA và chiếu về 512 chiều. | Cùng kho 50.000 đoạn. Câu hỏi chung dùng ít nhất 75% trọng số ảnh ở Jina. |
| [Liên kết vùng](results/config/wiki.json) | GroundingDINO phát hiện vùng. Qwen2.5-VL đề xuất quan hệ. Kiểm tra hình học giữ 482/877 cạnh. | Hai cặp người và áo ghép chéo trong ảnh Quan họ có IoU bằng 0. |

Trong danh mục phục vụ [kiểm tra thực thể](SourceCode/preprocessing/vqa_entity_pipeline.py), nhãn hỏi đáp giúp rà soát từ vựng. Để tránh rò rỉ nhãn, không dùng danh mục tổng hợp từ các tập này làm chỉ mục đánh giá.

## Kết quả thực nghiệm và đối chứng

Q1–Q4 học với hai truy vấn mỗi lô nhỏ, tích lũy tám lô trước một cập nhật AdamW. Với 10.000 truy vấn, mỗi seed có 625 cập nhật. Nhiệt độ là 0,07. Q1–Q3 dùng tốc độ học 10⁻⁵, Q4 dùng 2 × 10⁻⁵. [Lượt chạy theo seed](results/retrieval/all_runs.csv) · [Độ lệch chuẩn](results/retrieval/seed_sd.csv)

| Cấu hình | Recall@10 | MRR@10 | p95 (ms) | VRAM đỉnh (GiB) |
|---|---:|---:|---:|---:|
| Jina-CLIP v2 | 20,80% | 0,10440 | 339,24 | 5,80 |
| Vi-QM Q3 | 11,70% | 0,05559 | 455,30 | 6,53 |
| Vintern Q4 | 7,53% | 0,02947 | 105,34 | 7,22 |

Jina cao hơn Q3 [9,10 điểm phần trăm Recall@10](results/retrieval/cross_paired_ci.csv), KTC 95% từ 6,25 đến 11,89. Riêng [bước thêm PhoBERT](results/retrieval/paired_ci.csv) chỉ tăng 0,07 điểm, với khoảng từ −0,73 đến 0,84. Chưa đủ bằng chứng quy mức tăng cho nhánh ngôn ngữ.

Ở hai ảnh Tuồng, thêm tư liệu sửa một dự đoán “Cải lương” thành “Tuồng” nhưng lại đổi một đáp án đúng thành “Múa rối nước”. [Ngoài hai ví dụ](results/vqa/cases.json), V6-RAFT khôi phục 731/906 câu mất khớp và giữ 52/203 câu được sửa. Hai tỷ lệ đo hai hành vi khác nhau.

[Đường loss huấn luyện](results/training/loss.svg) · [Cấu hình bộ sinh](results/config/generation.json) · [Từng bước giải mã](results/config/full_test.json)

Trong 208 lần tìm đúng đoạn, chỉ 65 lần đoạn đó đứng đầu. Nếu bộ sinh chỉ đọc năm đoạn đầu, 50 truy vấn mất đoạn tham chiếu. [Phân bố thứ hạng](results/vision/rank_depth.csv) cho thấy phần đánh đổi khi rút ngắn ngữ cảnh.

## Hạn chế và đánh đổi

Độ trễ lấy từ 30 truy vấn mỗi lượt trên A100 40 GB. Q4 có p95 thấp nhất trong ba hàng trên, đổi lại Recall@10 thấp hơn Jina 13,27 điểm. Vi-WIT chỉ gán một đoạn tham chiếu cho mỗi truy vấn. [VietMEAgent](results/vqa/external.csv) dùng quy mô dữ liệu khác và chưa xác nhận cùng giao thức BLEU-4.

[Kiểm thử](tests/) · [Mã dựng ví dụ từ bản PDF trình chiếu gốc](scripts/replay_stage.py) · [Giấy phép MIT](LICENSE). Tệp PDF báo cáo trong repo có bố cục khác bản trình chiếu. [Notebook HSV](notebooks/01_hsv_ranking.ipynb) dùng bảng đếm đã trích từ đúng bảy ảnh.

<a id="documents"></a>

## Tài liệu và mã nguồn

[Pipeline](Documents/Pipelines/CS406-PIPELINE.pdf) · [Kiến trúc](Documents/ARCHITECTURE.md) · [Dữ liệu](data/DATA-CARD.md) · [Thiết kế thực nghiệm](Documents/EXPERIMENTS.md) · [Quyết định](Documents/DECISIONS.md) · [Tiến độ](Documents/PROGRESS.md) · [Cộng tác](Documents/COLLABORATION.md) · [Nguồn và giấy phép](Documents/THIRD_PARTY_NOTICES.md)

[Tài liệu tham khảo](Reference/README.md) · [Hồ sơ kiểm tra](Receipts/README.md) · [Hướng dẫn đóng góp](.github/CONTRIBUTING.md)

<a id="team"></a>

[Hoàng Nguyễn Minh Khang](https://github.com/JH111334) · [Huỳnh Lâm Bảo Khang](https://github.com/khanghl) · [Phạm Ngọc Minh](https://github.com/choeee766)
