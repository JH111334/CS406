# CS406 — Truy xuất ảnh văn hóa Việt Nam

## CS406 · Xử lý ảnh và ứng dụng

Từ thư mục chứa ảnh, tạo chỉ mục HSV trên CPU rồi mở giao diện đọc chỉ mục. Cài bằng `python -m pip install -r requirements-gallery.txt`. Ví dụ PowerShell tại thư mục gốc repo

~~~powershell
$env:CS406_IMAGES = "photos"
$env:CS406_INDEX = "local-index"
python -m SourceCode.gallery $env:CS406_IMAGES $env:CS406_INDEX
python -m streamlit run SourceCode/app.py
~~~

Để tái lập ví dụ Tuồng, cài PyMuPDF và chạy python -m scripts.replay_stage DS201_Presentation.pdf với [PDF nhóm tại 14d02b1](https://github.com/JH111334/DS201/blob/14d02b168c8dbc0bd9ec196f558e02b03eaa0273/report/DS201_Presentation.pdf). Ảnh 196 là truy vấn, ảnh 93 là Hát Xoan và ảnh 195 là Tuồng. Kết quả chỉ minh họa giới hạn của màu trên bảy ảnh.

Chọn một ảnh đã lập chỉ mục. Hệ thống loại bản trùng byte, kiểm SHA-256 và trả về ảnh, đường dẫn tương đối và khoảng cách. Khoảng cách nhỏ hơn biểu thị ảnh gần hơn. Giao diện này không dùng bộ sinh. Thư mục demo_ui giữ bản VCQA cũ để đối chiếu. Bảng [Vi-WIT](experiment/retrieval/stage1_viwit_summary.csv) từ DS201 14d02b1 đo truy xuất đoạn văn. Chưa có qrels để chấm kho ảnh.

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

- SourceCode, scripts và tests chứa mã nguồn, lệnh chạy và kiểm thử.
- Documents chứa tài liệu và trạng thái. Reference giữ nguồn bên ngoài.
- configs và data giữ cấu hình, metadata và con trỏ Git LFS. Receipts giữ biên nhận lịch sử.

Nhánh `Khang` bàn giao phần nền tảng trong `SourceCode/preprocessing` và bộ kiểm thử tương ứng. Xem [hướng dẫn và báo cáo](Documents/Foundation/README.md). Các phần downstream tiếp tục theo phân công nhóm.

Báo cáo kỹ thuật nằm trong [Documents](Documents/). [Trạng thái kiểm chứng](Documents/VERIFICATION-STATUS-20261121-R2.md) có lệnh replay, mẫu tạo cục bộ và biên nhận đã lọc. Chỉ tải dữ liệu khi cần chạy kiểm định dữ liệu thật.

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
