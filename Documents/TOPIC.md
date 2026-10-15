# Truy xuất ảnh văn hóa Việt Nam — CS406

Theo [quyết định](DECISIONS.md), CS406 chỉ truy xuất ảnh. Dùng [dataset](../data/DATA-CARD.md), gallery và protocol retrieval đã khóa; Basic RAG trước mKG-RAG.

| Hợp đồng | Nội dung |
|---|---|
| Input | Truy vấn tiếng Việt, gallery/version, K |
| Output | Image ID, rank, score, nguồn/context |
| Đánh giá | Retrieval qrels/evaluator riêng; không có generator hoặc VQA score |

[ARCHITECTURE](ARCHITECTURE.md) mô tả luồng, [EXPERIMENTS](EXPERIMENTS.md) khóa phép đánh giá. VQA là phạm vi repo [DS201](https://github.com/JH111334/DS201), không được triển khai như nhánh của repo này. QA labels không tự thay retrieval qrels.

[mKG-RAG](https://arxiv.org/abs/2508.05318v2) và [upstream pin](../THIRD_PARTY_NOTICES.md) là hướng development. Adaptation đề xuất, chưa reproduction/implementation/metric; qrels/split/model/compute HOLD.
