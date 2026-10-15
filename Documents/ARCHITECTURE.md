# Tiền xử lý — Modeling — Metrics của CS406

Tiền đề: [TOPIC](TOPIC.md), [dữ liệu](DATA.md) và [đánh giá](EXPERIMENTS.md). [Pipeline CS406](Pipelines/CS406-PIPELINE.pdf) là PDF gốc, giữ nguyên nội dung và trình bày; chưa có code hoặc benchmark.

| Giai đoạn | Input | Xử lý | Output |
|---|---|---|---|
| Tiền xử lý | Images, annotations, Cultural KB, manifest pin | Review links/quyền; group duplicates/source/entity; review qrels và split trước fitting | Gallery IDs, context có nguồn, query/qrels/group split |
| Basic RAG | Truy vấn tiếng Việt, gallery/context index, K | Retrieve/rank context gắn image ID; retrieval CPU trước | Ranked images, score, context và nguồn |
| mKG-RAG | Cùng gallery/query, train và budget | Graph theo document, alignment; document recall → graph search/expansion → rank ảnh | Ranked images và graph evidence |
| Metrics | Rankings + held-out qrels/config | Recall@K, MRR; nDCG@K khi qrels graded; paired cases/resources | Metric table, errors, CI và resource report |

Giữ gallery/split/encoder/K/evidence budget giữa baseline và development. Kd=10/Kg=10/l=1 là PAPER_REPORTED, chưa FINAL_USED. Qrels, QM/SGG/model và compute còn HOLD; không có answer generation hay VQA scoring trong CS406. Phạm vi trả lời câu hỏi nằm ở repo [DS201](https://github.com/JH111334/DS201).
