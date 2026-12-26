# Định danh ảnh và thực thể CS406

Bước [định danh](../../SourceCode/preprocessing/gallery_identity.py) tạo danh mục nháp từ gói dữ liệu theo mục, phiên bản 2.2. Mỗi ảnh có một mã định danh và giữ mọi lần xuất hiện ở nguồn. [Chỉ mục HSV](../ARCHITECTURE.md) đọc thư mục ảnh riêng, không yêu cầu gói đầu vào này.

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
py -3.12 -B -m preprocessing.gallery_identity --bundle <bundle-ảnh> --out <new-gallery>
py -3.12 -B -m unittest discover -s tests -p test_gallery_identity.py -v
```

Catalog và SQLite dùng đầu vào và đầu ra chỉ định khi chạy.

~~~powershell
py -3.12 -B scripts/build_cultural_entities.py --dataset <dataset-dir> --out <catalog-dir>
py -3.12 -B SourceCode/preprocessing/prepare_metadata_db.py <catalog-dir> <output.db>
~~~

Kaggle là tuyến tùy chọn. Lệnh launch cần thư mục stage và tệp kernel do người chạy chỉ định. Lệnh pull-merge cần đường dẫn catalog, kết quả raw và thư mục hợp nhất.

[Tổng quan](CS406-Foundation.pdf) · [Crawl](Crawl/CS406-Crawl.pdf) · [Module](Module/CS406-Module.pdf) · [Schema](Schema/CS406-Schema.pdf) · [DDL](Schema/schema.sql) · [Phạm vi nhóm](../COLLABORATION.md)
