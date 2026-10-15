# CS406 — Truy xuất ảnh văn hóa Việt Nam

Tìm và xếp hạng ảnh văn hóa Việt Nam theo truy vấn tiếng Việt, trả về image ID, score và bằng chứng có nguồn. Repo làm việc chung của **JH111334, khanghl và Minh Phạm**.

[Pipeline CS406](CS406-PIPELINE.pdf) · [Kiến trúc](Documents/ARCHITECTURE.md) · [Dữ liệu](data/DATA-CARD.md) · [Tiến độ](Documents/PROGRESS.md)

<a id="topic"></a>

## Đề tài và hợp đồng

| Thành phần | Phạm vi CS406 |
|---|---|
| Input | Truy vấn tiếng Việt, gallery/version và K |
| Output | Image ID, rank, score, nguồn/context |
| Đánh giá | Retrieval qrels/evaluator; không sinh answer hoặc chấm VQA |

1. **Baseline:** Basic RAG trên gallery/context đã khóa; truy xuất gắn image ID và nguồn.
2. **Development:** adaptation mKG-RAG sau baseline. Truy xuất document → tìm/mở rộng trên graph → xếp hạng ảnh.
3. **Đánh giá:** giữ cùng split, encoder và evidence budget; chi tiết ở [EXPERIMENTS](Documents/EXPERIMENTS.md).

Pipeline là **thiết kế đề xuất, chưa đánh giá thực nghiệm**. Qrels/split/model/compute còn HOLD; nhãn VQA không tự là gold truy xuất. Không đưa đáp án validation/test vào index hoặc graph. Nhánh VQA thuộc repo DS201, không là pipeline thứ hai của CS406.

Chỉ giữ PDF đúng môn, nguyên byte và trình bày đã chốt. Repo đồng hành [DS201](https://github.com/JH111334/DS201) tách riêng; dùng chung quyết định về dữ liệu/protocol khi phù hợp, không gộp output hoặc metric hai môn.

## Kiến trúc thư mục

```text
CS406/
├── README.md
├── CS406-PIPELINE.pdf
├── Documents/                   # Kỹ thuật, định hướng, quyết định và trạng thái
├── Reference/                   # Nguồn tham khảo theo người đóng góp
│   ├── JH111334/
│   ├── khanghl/
│   └── choeee766/
├── SourceCode/                  # Khung triển khai dự kiến
│   ├── preprocessing/
│   ├── baseline/
│   ├── development/
│   └── evaluation/
├── configs/
│   ├── baseline/
│   └── development/
├── data/                        # Metadata và LFS hiện có
│   ├── raw/
│   ├── processed/
│   └── splits/
├── Reports/
│   ├── figures/
│   └── tables/
├── Receipts/
├── scripts/
└── tests/
```

Các nhánh triển khai mới chỉ có `.gitkeep` để Git lưu cấu trúc; **chưa có mã nguồn, config chạy, test, model hoặc dịch vụ**. `SourceCode/preprocessing` chuẩn bị dữ liệu; `baseline` và `development` giữ hai phương án; `evaluation` dùng cùng contract. Không chạy model/compute trước khi các gate dữ liệu và đánh giá được mở.

`Documents` chứa nội dung nội bộ của project. `Reference` dành cho nguồn bên ngoài, thẻ nguồn và ghi chú theo người đóng góp; không thay quyết định/trạng thái project. `Reports` lưu báo cáo/hình/bảng; `Receipts` dành cho evidence run khi thực nghiệm được phép.

<a id="documents"></a>

## Tài liệu project

| Tài liệu | Nội dung |
|---|---|
| [ARCHITECTURE](Documents/ARCHITECTURE.md) | Input, xử lý, output theo từng giai đoạn |
| [DATA](Documents/DATA.md) và [data card](data/DATA-CARD.md) | Vai trò dữ liệu, provenance, split và nhãn cần review |
| [EXPERIMENTS](Documents/EXPERIMENTS.md) | Baseline/development, phép đánh giá và resource gates |
| [DECISIONS](Documents/DECISIONS.md) | Quyết định và lịch sử thay đổi |
| [PROGRESS](Documents/PROGRESS.md) | Phần đã kiểm và bước tiếp theo |
| [COLLABORATION](Documents/COLLABORATION.md) | Quy tắc làm việc chung và hướng dẫn agent |
| [THIRD_PARTY_NOTICES](Documents/THIRD_PARTY_NOTICES.md) | Nguồn phương pháp, giấy phép và attribution |

[mKG-RAG v2](https://arxiv.org/abs/2508.05318v2) và [upstream đã pin](Documents/THIRD_PARTY_NOTICES.md) là căn cứ cho hướng development, chưa là reproduction/implementation hoặc metric của nhóm. Dữ liệu dùng [Viet Cultural VQA](data/DATA-CARD.md) tại revision đã pin; quyền từng ảnh, qrels và các giới hạn giữ theo data card.

<a id="team"></a>

## Thành viên

| Thành viên | GitHub |
|---|---|
| JH111334 | [JH111334](https://github.com/JH111334) |
| khanghl | [khanghl](https://github.com/khanghl) |
| Minh Phạm | [choeee766](https://github.com/choeee766) |

Cả ba cùng làm dữ liệu, baseline và đánh giá. Phân công người phụ trách/review theo issue; không tự gán nhiệm vụ. Đọc [cách đóng góp](.github/CONTRIBUTING.md) trước khi sửa, giữ provenance và cập nhật quyết định/trạng thái khi cần.

## Giấy phép

[MIT](LICENSE) áp dụng cho phần nhóm sở hữu. Dataset, paper và nguồn bên thứ ba giữ giấy phép riêng trong [data card](data/DATA-CARD.md) và [notices](Documents/THIRD_PARTY_NOTICES.md).
