# Kế hoạch đánh giá CS406

Theo [TOPIC](../README.md#topic) và [DATA](DATA.md), làm Basic RAG baseline trước mKG-RAG; metrics chưa chạy. Chỉ đánh giá truy xuất ảnh.

## Contract retrieval

Khóa gallery/query/qrels/group split/K/evaluator hash. K=1/5/10 là đề xuất. Recall@K dùng judged relevant images; MRR dùng rank relevant đầu tiên; nDCG@K khi qrels graded. Báo judged coverage/unjudged policy; nhãn VQA không tự là qrels.

Cùng encoder/gallery/evidence budget; ablate từng thành phần graph. Chấm alias/chủ thể dễ nhầm/thiếu context trên slice đủ mẫu; paired wins/ties/losses, counterexamples và seed/CI.

## Split và resources

Group exact/near-duplicates và source/entity trước split; preprocessing học chỉ fit train. Nếu tạo query từ QA, group paraphrase trước split; answer val/test không vào index/graph/tuning. Test không chọn cấu hình. Ghi config/data/code/evaluator hash, latency, invalid và RAM/VRAM peak. Retrieval CPU trước; graph sau resource gate. Qrels/split/model/compute HOLD.

CS406 không chấm Normalized EM/Token F1 hoặc sinh answer. VQA gold/scorer thuộc [DS201](https://github.com/JH111334/DS201); không gộp metric hoặc kết quả hai môn.
