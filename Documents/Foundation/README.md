# Định danh ảnh và thực thể CS406

Tạo gallery item nháp từ bundle section semeval v2.2. Mỗi ảnh có một item trong gallery và giữ mọi lần xuất hiện ở nguồn.

## Đầu vào

Bundle READY có documents, image_assets, document_images và blob ảnh. Lexicon tùy chọn gồm entity_id, label và aliases.

## Xử lý

Kiểm SHA-256 của bảng và blob. ID ảnh dựa trên SHA-256 của byte, ID item dựa trên gallery và asset. Title cấp đề xuất chủ thể. Caption cấp entity mention theo lexicon với quote và offset Unicode.

## Đầu ra

gallery_items.jsonl, MANIFEST.json và READY. Mỗi mention là CANDIDATE. Gallery là draft và các item có is_searchable=false.

## Điểm bàn giao

Cấp gallery và provenance để nhóm review, chốt gallery rồi triển khai truy xuất và đánh giá.

Ví dụ lexicon cho một thực thể `[{"entity_id":"local:khue-van-cac","label":"Khuê Văn Các","aliases":[]}]`.

## Chạy từ gốc repo

Thay các giá trị trong dấu góc trước khi chạy. Thêm `--lexicon <lexicon.json>` để đối chiếu caption và nối title khớp toàn bộ alias với entity ID đã khai báo. Offset là khoảng nửa mở theo ký tự Unicode trên chuỗi NFC. Đường dẫn ảnh tính từ thư mục bundle đầu vào.

```powershell
$env:PYTHONPATH = 'SourceCode'
py -3.12 -B -m preprocessing.gallery_identity --bundle <bundle-DS201> --out <new-gallery>
py -3.12 -B -m unittest discover -s tests -p test_gallery_identity.py -v
```

[Tổng quan](CS406-Foundation.pdf) · [Bản Word](Foundation.docx) · [Crawl](Crawl/CS406-Crawl.pdf) · [Module](Module/CS406-Module.pdf) · [Schema](Schema/CS406-Schema.pdf) · [DDL](Schema/schema.sql) · [Phạm vi nhóm](../COLLABORATION.md)
