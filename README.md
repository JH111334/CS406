# Vi-QM · Retrieving Vietnamese Cultural Documents from Images and Questions

**Truy xuất tư liệu văn hóa Việt Nam từ ảnh và câu hỏi bằng biểu diễn đa phương thức**

<a id="team"></a>

| Thông tin | Nội dung |
|---|---|
| Trường | Trường Đại học Công nghệ Thông tin, Đại học Quốc gia Thành phố Hồ Chí Minh (UIT, ĐHQG-HCM) |
| Khoa | Khoa học Máy tính |
| Môn học | CS406 – Xử lý ảnh và ứng dụng |
| Giảng viên hướng dẫn | Cáp Phạm Đình Thăng |
| Sinh viên thực hiện | [Hoàng Nguyễn Minh Khang](https://github.com/JH111334), [Huỳnh Lâm Bảo Khang](https://github.com/khanghl) và [Phạm Ngọc Minh](https://github.com/choeee766) |

[Báo cáo trong repo](results/report.pdf) · [Slide](https://www.canva.com/d/ixyIyyI_5OdDGpb) · [Notebook truy xuất](notebooks/02_viwit_retrieval.ipynb) · [Demo](SourceCode/demo_ui/README.md) · [Chạy trên CPU](#quick-start) · [Kết quả](results/README.md) · [Tái lập](#notebooks)

<a id="topic"></a>

## Vì sao ảnh Tuồng lại tìm ra Hát Xoan?

Trong [ví dụ bảy ảnh sân khấu](notebooks/01_hsv_ranking.ipynb), ảnh truy vấn là **Tuồng 000031**. Cả khoảng cách Euclid lẫn khoảng cách cosine đều xếp ảnh Hát Xoan trước ảnh Tuồng 000003. Hai ảnh có thể giống nhau về màu sắc dù nhân vật có trang phục và cách hóa trang khác nhau.

Nếu người xem hỏi về cách hóa trang, hệ thống cần tìm đoạn văn mô tả đúng chi tiết đó. **Việc cho câu hỏi tương tác với đặc trưng vùng ảnh và bổ sung biểu diễn tiếng Việt có giúp đưa đoạn tham chiếu lên đầu danh sách không?**

<a id="architecture"></a>

1. [Tìm ảnh theo màu](SourceCode/gallery.py). Ứng dụng đọc khung hình đầu, chỉnh hướng theo EXIF và [chia mỗi kênh HSV thành 8 khoảng](SourceCode/features/extract_histogram.py). Histogram 512 chiều được chuẩn hóa L1. [Bộ xếp hạng](SourceCode/retrieval/search_engine.py) so sánh các vector, sau đó ứng dụng loại chính ảnh truy vấn theo mã băm.
2. [Tìm đoạn bằng ảnh và câu hỏi](results/config/retrieval.json). Vi-QM cơ sở dùng 32 truy vấn của Q-Former để đọc đặc trưng từ EVA-ViT-g đã đóng băng. Biến thể thứ hai thêm bộ biến đổi câu hỏi hai lớp. Biến thể thứ ba dùng một cổng học được để kết hợp thêm vector của PhoBERT.
3. [Đối chiếu vùng ảnh với văn bản](notebooks/03_wiki1421_evidence.ipynb). Trên Wiki1421, Grounding DINO phát hiện vùng ảnh. Hệ thống kiểm tra quan hệ giữa hai vùng với vị từ và thực thể trong cùng mục bài viết. Ví dụ, với ảnh Quan họ, cần ghép đúng từng người với áo của họ trước khi dùng quan hệ làm bằng chứng.

```mermaid
flowchart LR
    A["Ảnh truy vấn"] --> H["Histogram HSV"] --> I["Ảnh gần nhất"]
    A --> V["Đặc trưng vùng ảnh"]
    Q["Câu hỏi tiếng Việt"] --> M["Vi-QM"]
    V --> M
    M --> R["Xếp hạng đoạn Vi-WIT"]
    W["Ảnh và văn bản Wiki1421"] --> E["Vùng ảnh và quan hệ"] --> P["Đoạn nguồn cho hỏi đáp"]
```

*Ba phép thử có đầu ra riêng. Ví dụ HSV xếp hạng sáu ảnh. Vi-WIT đo thứ hạng đoạn văn. Wiki1421 dùng để kiểm tra liên kết giữa vùng ảnh và văn bản trong ứng dụng hỏi đáp.*

## Kết quả trên 1.000 truy vấn Vi-WIT

Mỗi truy vấn gồm một ảnh và một câu hỏi, có một đoạn tham chiếu trong kho 50.000 đoạn. Recall@k là tỷ lệ truy vấn tìm được đoạn đó trong k vị trí đầu. MRR@10 lấy trung bình nghịch đảo thứ hạng, tính 0 nếu đoạn nằm ngoài mười vị trí đầu.

| Bộ truy xuất | Recall@1 (%) | Recall@5 (%) | Recall@10 (%) | MRR@10 |
|---|---:|---:|---:|---:|
| Vi-QM cơ sở (Q1) | 3,27 | 8,43 | 11,57 | 0,05594 |
| Thêm bộ biến đổi câu hỏi (Q2) | 3,37 | 8,23 | 11,63 | 0,05593 |
| Thêm nhánh PhoBERT và cổng (Q3) | 3,33 | 8,47 | 11,70 | 0,05559 |
| Jina-CLIP v2, giữ nguyên trọng số | **6,50** | **15,80** | **20,80** | **0,10440** |

Điểm của từng biến thể Vi-QM là trung bình trên ba seed 17, 42 và 73. Jina-CLIP v2 được đánh giá một lần. Q3 cao hơn Q1 **0,13 điểm phần trăm Recall@10**. Khoảng tin cậy 95% từ −0,63 đến 0,91 chứa 0. Q3 tăng ở seed 42 nhưng giảm ở seed 17 và 73. Hai thành phần bổ sung chưa cải thiện thứ hạng một cách nhất quán.

Jina-CLIP v2 đứng đầu trong tám cấu hình. Trong 208 truy vấn tìm thấy đoạn tham chiếu ở mười vị trí đầu, 65 truy vấn khớp ngay hạng nhất, 93 ở hạng 2–5 và 50 ở hạng 6–10. Nếu chỉ giữ năm đoạn, hệ thống bỏ sót 50 trường hợp cuối.

[Điểm tám cấu hình](results/retrieval/summary.csv) · [Từng lượt chạy](results/retrieval/all_runs.csv) · [Độ lệch chuẩn](results/retrieval/seed_sd.csv) · [So sánh ghép cặp](results/retrieval/paired_ci.csv) · [Phân bố thứ hạng](results/vision/rank_depth.csv)

[![Recall của tám cấu hình truy xuất đoạn trên Vi-WIT](results/overview.svg)](results/retrieval/summary.csv)

### Từ vùng ảnh đến bằng chứng

Trên [4.369 ảnh Wiki1421](results/config/wiki.json), hệ thống phát hiện 12.357 vùng. Sau khi lọc còn 482 quan hệ ở cấp ảnh. Trong đó, 457 quan hệ gắn được với văn bản, tạo ra 581 lượt đối chiếu theo vị trí xuất hiện. Trong 397 lượt có căn cứ cùng mục, chỉ 46 lượt khớp vị từ. Mô hình xác nhận 6 trong 8 lượt qua được các bước lọc cuối. Tỷ lệ này chỉ mô tả tám lượt đã chọn.

Trong [thử nghiệm hỏi đáp trên 20.418 câu](results/vqa/models.csv), ba bộ chọn dùng chung trọng số của [CulturalPangea-7B](https://huggingface.co/neulab/CulturalPangea-7B) sau tinh chỉnh. Token F1 đạt 44,26% khi giữ hạng kết hợp, 44,29% khi xếp theo thực thể và 43,99% khi duyệt thêm quan hệ. Nhánh cuối giải mã theo lô 32, hai nhánh đầu giải mã từng câu. Chưa thể quy chênh lệch cho riêng cách chọn đoạn.

[Đối chiếu quan hệ](results/vision/relations.json) · [Hai trường hợp Tuồng](results/vqa/cases.json) · [Thiết kế thí nghiệm](Documents/EXPERIMENTS.md)

<a id="quick-start"></a>

## Chạy thử trên CPU

Chạy từ thư mục gốc với Python 3.12. Trên Windows, nếu `python` trỏ đến phiên bản khác, thay `python` bằng `py -3.12` trong các lệnh dưới đây. Lệnh đầu đọc [kết quả HSV](results/vision/ranking.csv) và in hai ảnh gần nhất theo Euclid. Cả ba lệnh chỉ dùng thư viện chuẩn.

```bash
python -B -c "import csv; f=open('results/vision/ranking.csv',encoding='utf-8-sig'); print([(r['candidate'],r['distance']) for r in csv.DictReader(f) if r['metric']=='euclidean'][:2])"
python -B notebooks/review.py
python -B -m unittest discover -s notebooks
```

Kết quả dự kiến là `[('93', '0.1483'), ('195', '0.1956')]`. [Mã ảnh và số đếm HSV](results/vision/hsv.json) cho biết ảnh 93 là Hát Xoan và ảnh 195 là Tuồng. Hai lệnh sau kiểm tra mã băm, các bảng tổng hợp và phép tính trong notebook.

Để kiểm tra tác động của độ đo, xem [kiểm thử xếp hạng](tests/test_gallery.py). Hai vị trí đầu giữ nguyên khi đổi sang cosine, nhưng ảnh 90 và 191 đổi chỗ ở hạng 3 và 4. Bộ thử còn bao gồm ảnh trùng byte và trường hợp yêu cầu nhiều kết quả hơn số ảnh còn lại.

### Tìm kiếm với ảnh của bạn

Đặt ít nhất hai ảnh khác nhau về nội dung tệp vào thư mục `photos`. Trong PowerShell, chạy lần lượt các lệnh sau. Chọn thư mục mới cho chỉ mục.

```powershell
python -m pip install -r requirements-gallery.txt
python -B -m unittest discover -s tests
$env:CS406_IMAGES = "photos"
$env:CS406_INDEX = "local-index"
python -B -m SourceCode.gallery photos local-index
python -m streamlit run SourceCode/app.py --server.address=127.0.0.1
```

Thẻ **Kho ảnh** cho phép đổi ảnh và khoảng cách. Thẻ **Truy xuất đoạn văn** hiển thị kết quả Vi-WIT đã lưu. Khi thay ảnh, hãy dựng lại chỉ mục. [Demo Wiki40](SourceCode/demo_ui/README.md) dùng kho và chỉ mục riêng.

<a id="notebooks"></a>

## Tái lập thí nghiệm

| Thành phần | Nội dung có thể kiểm tra |
|---|---|
| [SourceCode](SourceCode/README.md) | [Lập chỉ mục](SourceCode/features/build_index.py), tìm ảnh và [đóng gói kết quả](SourceCode/evidence/evidence_packager.py) |
| [notebooks](notebooks/README.md) | Năm notebook về HSV, Vi-WIT, Wiki1421, [LoRA](notebooks/04_lora_training.ipynb) và [lỗi hỏi đáp](notebooks/05_vqa_errors.ipynb) |
| [results/config](results/config/README.md) | Cách chia tập, siêu tham số, bộ mã hóa và điều kiện đo |
| [results](results/README.md) | Bảng điểm, [độ trễ và bộ nhớ](results/retrieval/summary.csv), [mã băm](results/sha256.json) |
| [tests](tests/) và [scripts](scripts/) | [Kiểm thử kho ảnh](tests/test_gallery.py), [đặc trưng và truy xuất](tests/test_features_retrieval.py), [kiểm tra kiến trúc](scripts/check_architecture.py) |
| [Documents](Documents/ARCHITECTURE.md) | [Sơ đồ hệ thống](Documents/Pipelines/CS406-PIPELINE.pdf), [quyết định](Documents/DECISIONS.md) và [phạm vi đã kiểm chứng](Documents/PROGRESS.md) |

Ba biến thể Vi-QM dùng 10.000 truy vấn huấn luyện, 1.000 truy vấn kiểm định và 1.000 truy vấn kiểm thử. Mỗi lượt học dùng hàm mất mát tương phản InfoNCE, bộ tối ưu AdamW, tốc độ học 10⁻⁵, nhiệt độ 0,07, hai truy vấn mỗi lô nhỏ và tích lũy tám lô cho mỗi lần cập nhật. Mỗi seed có 625 bước. Khoảng tin cậy dùng 10.000 lần bootstrap theo 829 nhóm bài hoặc ảnh.

Các notebook đối chiếu kết quả đã lưu. Để huấn luyện lại Vi-QM cần chuẩn bị tập truy vấn, kho đoạn, trọng số và môi trường GPU theo [cấu hình gốc](results/config/retrieval.json). Ứng dụng HSV chạy độc lập với các tài nguyên này.

<a id="documents"></a>

## Nguồn dữ liệu và tài liệu tham khảo

### Dữ liệu

- [Vi-VLM/Vista](https://huggingface.co/datasets/Vi-VLM/Vista) cung cấp phần `vi_wit` dùng để tạo truy vấn ảnh và câu hỏi theo thiết kế M2KR trong [PreFLMR](https://arxiv.org/abs/2402.08327). Các đoạn tham chiếu này chỉ dùng cho truy xuất văn bản.
- [Viet Cultural VQA](https://huggingface.co/datasets/Dangindev/viet-cultural-vqa) cung cấp ảnh, câu hỏi và đáp án cho phần hỏi đáp. Trang dữ liệu hướng dẫn trích dẫn [VietMEAgent](https://arxiv.org/abs/2511.09058). Nhãn đáp án chưa xác định độ liên quan của các ảnh trong toàn kho. Xem [hồ sơ dữ liệu](data/DATA-CARD.md).
- [Wikipedia tiếng Việt](https://vi.wikipedia.org/) cung cấp văn bản và ảnh cho [Wiki1421](results/config/wiki.json).

### Phương pháp

- [mKG-RAG](https://doi.org/10.1145/3805712.3809680), Xu Yuan, Liangbo Ning, Qingqing Ye, Wenqi Fan và Qing Li, SIGIR 2026, tr. 2274–2285. Nhóm tham khảo cách biến đổi câu hỏi và liên kết thực thể giữa ảnh với văn bản. Trên Vi-WIT, Q2 kiểm tra bước biến đổi câu hỏi và Q3 kiểm tra thêm nhánh tiếng Việt. [Bản arXiv](https://arxiv.org/abs/2508.05318) · [Mã của tác giả tại phiên bản nhóm tham khảo](https://github.com/xandery-geek/mKG-RAG/tree/e9cc3f5728bb8cf1d3904614532a7345db0f0f47) · [Mã phiên bản và giấy phép](Reference/upstream.json)
- [BLIP-2](https://proceedings.mlr.press/v202/li23q.html) cung cấp kiến trúc Q-Former cho Vi-QM. Q3 kết hợp đặc trưng này với biểu diễn câu hỏi từ [PhoBERT](https://aclanthology.org/2020.findings-emnlp.92/).
- [Jina-CLIP v2](https://arxiv.org/abs/2412.08802) là bộ mã hóa đối chứng trên Vi-WIT. [Grounding DINO](https://arxiv.org/abs/2303.05499) phát hiện vùng ảnh trên Wiki1421. Xem [vai trò của từng mô hình](Reference/README.md).

<details>
<summary>BibTeX cho bài mKG-RAG tại SIGIR 2026</summary>

```bibtex
@inproceedings{yuan2026mkgrag,
  author    = {Xu Yuan and Liangbo Ning and Qingqing Ye and Wenqi Fan and Qing Li},
  title     = {{mKG-RAG}: Leveraging Multimodal Knowledge Graphs in Retrieval-Augmented Generation for Knowledge-intensive {VQA}},
  booktitle = {Proceedings of the 49th International ACM SIGIR Conference on Research and Development in Information Retrieval},
  year      = {2026},
  pages     = {2274--2285},
  doi       = {10.1145/3805712.3809680}
}
```

</details>

[BibTeX của báo cáo trong repo](results/latex/references.bib) · [LaTeX](results/latex/main.tex) · [Nguồn và quyền sử dụng](Documents/THIRD_PARTY_NOTICES.md) · [Giấy phép mã nguồn](LICENSE) · [Cộng tác](Documents/COLLABORATION.md)
