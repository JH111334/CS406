# CS406 - Kiến Trúc Pipeline và Đặc Tả Module Hệ Thống

Bản thiết kế ban đầu mô tả cả các thành phần dự kiến. [Kiến trúc đã triển khai](../ARCHITECTURE.md) và [kết quả kiểm thử](../../results/README.md) xác định phạm vi bàn giao.

**Đề tài:** Truy xuất tài nguyên ảnh di sản văn hóa Việt Nam (Visual Asset Retrieval)  
**Bộ dữ liệu:** `Viet-Cultural-VQA` (28.505 tệp ảnh trên đĩa; 27.461 tài nguyên ảnh duy nhất)  
**Thời gian cập nhật:** Tháng 11/2026

---

## PHẦN 1: KIẾN TRÚC PIPELINE — BẢN BASELINE HISTOGRAM VÀ FULL DEVELOPMENT

Hệ thống được thiết kế theo nguyên tắc phân tách rõ ràng giữa hai giai đoạn: **Baseline** (chạy trên CPU bằng các kỹ thuật xử lý ảnh kinh điển) và **Full Development** (nâng cấp mô hình nhúng đa phương thức kết hợp truyền bằng chứng Evidence cho Q&A).

### 1. Luồng xử lý Baseline (HSV Color Histogram 512D)

Kiến trúc Baseline gồm 2 luồng độc lập:

#### A. Luồng Offline — Lập chỉ mục sẵn (Chạy 1 lần duy nhất)
1. **Bước 01: Kho ảnh & VQA:** Tập hợp 28.505 ảnh trên đĩa và tệp chú thích JSON. Lọc 1.044 ảnh trùng byte thành 27.461 tài nguyên ảnh duy nhất.
2. **Bước 02: Tiền xử lý ảnh:** Đọc từng ảnh bằng OpenCV, chuẩn hóa kích thước về cố định $256 \times 256$ pixels, chuyển đổi hệ màu từ BGR sang HSV. Trích xuất định danh Image ID và nhặt nhãn thực thể.
3. **Bước 03: Vector đặc trưng:** Tính toán histogram màu 3D không gian HSV với $8 \times 8 \times 8 = 512$ bins. Chuẩn hóa vector bằng chuẩn L1 (tổng các phần tử bằng 1.0) nhằm loại bỏ sự phụ thuộc vào kích thước điểm ảnh gốc.
4. **Bước 04: Chỉ mục & Metadata:** Gom toàn bộ 27.461 vector thành một ma trận NumPy 2D kích thước $(27461, 512)$ lưu dưới dạng tệp `.npy`. Lưu trữ bảng thông tin tổng quát gồm 2 câu hỏi đầu VQA (Nhận diện chủ thể + Mô tả hành cảnh) vào cơ sở dữ liệu SQLite để tra cứu tức thời $O(1)$.

#### B. Luồng Online — Truy vấn người dùng (Thực thi thời gian thực)
1. **Bước 01: Ảnh truy vấn:** Người dùng tải ảnh lên qua giao diện web (định dạng RGB/BGR thông dụng), chọn tham số số lượng kết quả $K \in \{5, 10, 20\}$.
2. **Bước 02: Mã hóa truy vấn:** Sử dụng chính xác hàm tiền xử lý của luồng offline (Resize $256 \times 256$, BGR sang HSV, tính 512 bins HSV, chuẩn hóa L1) để tạo vector truy vấn 512D.
3. **Bước 03: So khớp & Top-K:** Tính khoảng cách Euclidean ($L_2$) giữa vector truy vấn và ma trận 512D đã nạp sẵn trên RAM bằng phép tính vector hóa của NumPy. Sắp xếp tăng dần theo khoảng cách và trích xuất Top-K ảnh gần nhất.
4. **Bước 04: Hiển thị kết quả:** Render giao diện Streamlit hiển thị ảnh truy vấn, lưới $K$ ảnh tương đồng kèm độ tương tự, tên chủ thể văn hóa (Q1) và mô tả hành cảnh (Q2).

---

### 2. Định hướng mở rộng Full Development (Multimodal Embedding & Evidence Q&A)

Phiên bản Full Development giữ nguyên cấu trúc phân luồng Offline/Online nhưng thay thế lõi trích xuất và bổ sung module truyền bằng chứng cho Q&A:
- **Thay thế Histogram bằng Vision-Language Embedding:** Sử dụng mô hình học sâu (như SigLIP hoặc CLIP tiếng Việt) để ánh xạ cả ảnh và câu truy vấn văn bản tự nhiên về cùng một không gian vector đa chiều (768 chiều). Nhờ đó hỗ trợ tìm kiếm cả dạng Text-to-Image và Image-to-Image.
- **Reranking theo thực thể văn hóa (Entity Space Reranking):** Kết hợp thuật toán Reciprocal Rank Fusion hoặc bỏ phiếu thực thể (Entity Voting) dựa trên 3.555 thực thể canonical đã chuẩn hóa để ưu tiên các bức ảnh có cùng chủ thể di sản.
- **[MODULE CỐT LÕI MỚI] Gói Bằng Chứng Văn Hóa (Evidence Packager):** Toàn bộ Top-K ảnh tìm được cùng các trường thông tin chuẩn (Image ID, tên di sản chuẩn xác, bối cảnh văn hóa) được đóng gói thành một cấu trúc **Bằng chứng (Evidence Packet)** sạch.
- **Mô hình VLM / LLM Trả Lời Câu Hỏi (Evidence-Grounded Q&A):** Mô hình ngôn ngữ hoặc thị giác nhận Gói Bằng Chứng để trả lời trực tiếp thắc mắc của người dùng về di sản (ví dụ: cách thức sử dụng nhạc cụ, ý nghĩa ngày lễ, nguồn gốc trang phục) dựa trên căn cứ thực tế, loại bỏ hoàn toàn hiện tượng sinh thông tin ảo giác (hallucination).

---

## PHẦN 2: DANH SÁCH CÁC MODULE HỆ THỐNG KÈM INPUT VÀ OUTPUT

Hệ thống được chia thành 6 module độc lập, giao tiếp với nhau qua các tệp tin trung gian chuẩn:

| Tên Module | Chức năng cốt lõi | Input (Đầu vào) | Output (Đầu ra) |
| :--- | :--- | :--- | :--- |
| **Module 1: Preprocessing & Data Ingest** | Quét dữ liệu thô, loại bỏ trùng lặp byte, gán Image ID, trích xuất 2 câu hỏi đầu VQA vào cơ sở dữ liệu metadata. | • Thư mục 28.505 ảnh gốc.<br>• Tệp `vietnamese_vqa_dataset.json`.<br>• Tệp `vietnamese_cultural_knowledge.json`. | • `image_assets.jsonl` (27.461 ảnh duy nhất).<br>• `general_info_table.jsonl` (Image ID, Q1, Q2).<br>• SQLite DB `metadata.db` tra cứu O(1). |
| **Module 2: Feature Extraction** | **Baseline:** Đọc ảnh, resize $256 \times 256$, đổi hệ màu sang HSV, tính histogram $8 \times 8 \times 8$, chuẩn hóa L1.<br>**Full Dev:** Vision Encoder trích xuất vector 768 chiều. | • Tệp ảnh bất kỳ trên đĩa (JPG/PNG). | • Vector NumPy 1D kích thước `(512,)`, kiểu `float32` (Baseline).<br>• Vector Embedding `(768,)` (Full Dev). |
| **Module 3: Indexing & Storage** | Duyệt toàn bộ gallery, gọi hàm trích xuất hàng loạt và lưu ma trận 2D cùng mảng khóa định danh ra đĩa. | • 27.461 tệp ảnh đã chuẩn hóa.<br>• Danh sách Image ID từ Module 1. | • `features_histogram_512d.npy` $(27461, 512)$.<br>• `image_ids.npy` $(27461,)$. |
| **Module 4: Retrieval & Ranking Engine** | Nạp ma trận lên RAM, nhận vector truy vấn, tính khoảng cách Euclidean hàng loạt trên CPU và ghép nối metadata Top-K. | • Vector ảnh truy vấn `(512,)`.<br>• Tham số số lượng $K$.<br>• Ma trận chỉ mục và CSDL metadata. | • Danh sách Top-K phần tử: mỗi phần tử gồm `image_id`, khoảng cách, đường dẫn và thông tin Q1, Q2. |
| **Module 5: Evidence Packager (Mở rộng Q&A)** | Nhận kết quả Top-K từ Module 4, đóng gói ảnh, Image ID và metadata thành cấu trúc Bằng chứng chuẩn truyền sang mô hình Q&A. | • Danh sách Top-K ảnh tìm được.<br>• Câu hỏi văn hóa của người dùng.<br>• Bảng metadata SQLite. | • Cấu trúc JSON Evidence: danh sách hiện vật kèm Image ID, tên di sản chuẩn xác, mô tả bối cảnh và câu hỏi người dùng cần trả lời. |
| **Module 6: UI Presentation & Q&A Web App** | Tạo ứng dụng web tương tác bằng Streamlit cho phép upload ảnh, chọn $K$, hiển thị kết quả và câu trả lời Q&A có căn cứ bằng chứng. | • Ảnh upload và câu hỏi từ người dùng.<br>• Kết quả từ Module 4 và Module 5. | • Giao diện trực quan gồm ảnh truy vấn, lưới K ảnh tương đồng, thẻ thông tin văn hóa và câu trả lời Q&A. |

---

## PHẦN 3: CÁC FILE PYTHON CẦN CODE TRONG MỖI MODULE VÀ CHỨC NĂNG

Cấu trúc thư mục mã nguồn:
```
src/
├── preprocessing/
│   └── prepare_metadata_db.py     # Module 1: Xử lý VQA JSON và nạp bảng SQLite
├── features/
│   ├── extract_histogram.py       # Module 2: Trích xuất HSV Histogram 512 chiều
│   └── build_index.py             # Module 3: Lập chỉ mục ma trận toàn bộ kho ảnh
├── retrieval/
│   └── search_engine.py           # Module 4: Tìm kiếm khoảng cách Euclidean Top-K
├── evidence/
│   └── evidence_packager.py       # Module 5: Đóng gói bằng chứng truyền sang Model Q&A
└── app.py                         # Module 6: Giao diện web Streamlit hoàn chỉnh
```

### Chi tiết từng file:

#### 1. `src/preprocessing/prepare_metadata_db.py` (Module 1)
```python
import sqlite3, json

def create_metadata_database(vqa_json_path: str, db_out_path: str):
    # Doc file JSON VQA va tao bang SQLite luu Image ID cung 2 cau hoi dau
    conn = sqlite3.connect(db_out_path)
    cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS general_info (
        image_id TEXT PRIMARY KEY,
        category TEXT,
        subject_name TEXT,
        context_desc TEXT,
        image_path TEXT
    )''')
    with open(vqa_json_path, "r", encoding="utf-8") as f:
        items = json.load(f)
    for item in items:
        img_id = item.get("image_id")
        q = item.get("questions", [])
        q1 = q[0].get("answer", "") if len(q) > 0 else ""
        q2 = q[1].get("answer", "") if len(q) > 1 else ""
        cur.execute("INSERT OR REPLACE INTO general_info VALUES (?, ?, ?, ?, ?)",
                    (img_id, item.get("category", ""), q1, q2, item.get("image_path", "")))
    conn.commit()
    conn.close()
```

#### 2. `src/features/extract_histogram.py` (Module 2)
```python
import cv2, numpy as np

def extract_hsv_histogram(image_path: str, bins: tuple = (8, 8, 8)) -> np.ndarray:
    # Doc anh tu duong dan, resize 256x256, tinh histogram HSV 512 chieu va chuan hoa L1
    img = cv2.imread(image_path)
    if img is None:
        return np.zeros(512, dtype=np.float32)
    # Resize co dinh de anh khong bi lech so luong pixel khi tinh tong
    img_resized = cv2.resize(img, (256, 256))
    hsv = cv2.cvtColor(img_resized, cv2.COLOR_BGR2HSV)
    # Tinh histogram tren ca 3 kenh mau H (0-180), S (0-256), V (0-256)
    hist = cv2.calcHist([hsv], [0, 1, 2], None, bins, [0, 180, 0, 256, 0, 256])
    vec = hist.flatten()
    # Chuan hoa L1 de tong cac phan tu bang 1
    norm = np.sum(vec)
    if norm > 0:
        vec = vec / norm
    return vec.astype(np.float32)
```

#### 3. `src/features/build_index.py` (Module 3)
```python
import os, numpy as np
from src.features.extract_histogram import extract_hsv_histogram

def build_all_features(image_list: list, out_dir: str):
    # Chay trich xuat histogram cho toan bo anh va luu file ma tran numpy
    os.makedirs(out_dir, exist_ok=True)
    all_vecs = []
    all_ids = []
    for idx, (img_id, path) in enumerate(image_list):
        vec = extract_hsv_histogram(path)
        all_vecs.append(vec)
        all_ids.append(img_id)
        # In tien do sau moi 1000 anh de theo doi
        if (idx + 1) % 1000 == 0:
            print(f"Da xu ly xong {idx + 1} / {len(image_list)} anh...")
    # Gom cac vector 1D thanh ma tran 2D kich thuoc N x 512
    feature_matrix = np.vstack(all_vecs)
    np.save(os.path.join(out_dir, "features_histogram_512d.npy"), feature_matrix)
    np.save(os.path.join(out_dir, "image_ids.npy"), np.array(all_ids))
    print("Luu ma tran thanh cong!")
```

#### 4. `src/retrieval/search_engine.py` (Module 4)
```python
import sqlite3, numpy as np
from src.features.extract_histogram import extract_hsv_histogram

class HistogramSearchEngine:
    # Lop quan ly tim kiem anh theo dac trung histogram mau sac
    def __init__(self, matrix_path: str, ids_path: str, db_path: str):
        # Nap ma tran dac trung, mang ID va ket noi toi database metadata
        self.features = np.load(matrix_path)
        self.image_ids = np.load(ids_path)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)

    def search(self, query_img_path: str, top_k: int = 10) -> list:
        # Trich xuat vector anh truy van, tinh khoang cach Euclid va lay Top-K anh gan nhat
        q_vec = extract_hsv_histogram(query_img_path)
        dists = np.linalg.norm(self.features - q_vec, axis=1)
        top_indices = np.argsort(dists)[:top_k]
        results, cur = [], self.conn.cursor()
        for idx in top_indices:
            row = cur.execute("SELECT subject_name, context_desc, image_path FROM general_info WHERE image_id=?",
                              (str(self.image_ids[idx]),)).fetchone()
            if row:
                results.append({
                    "id": self.image_ids[idx],
                    "score": float(dists[idx]),
                    "subject": row[0],
                    "desc": row[1],
                    "path": row[2]
                })
        return results
```

#### 5. `src/evidence/evidence_packager.py` (Module 5 - Đóng gói bằng chứng cho Q&A)
```python
def build_evidence_packet(query_text: str, top_results: list) -> dict:
    # Dong goi Top-K ket qua thanh bo bang chung metadata chuan truyen cho Model tra loi Q&A
    evidence_items = []
    for r in top_results:
        evidence_items.append({
            "image_id": r["id"],
            "subject": r["subject"],
            "context": r["desc"],
            "distance": round(r["score"], 3)
        })
    return {"user_query": query_text, "evidence": evidence_items}
```

#### 6. `app.py` (Module 6)
```python
# Giao dien web Streamlit tim kiem anh di san van hoa theo dac trung mau sac
import os, tempfile, streamlit as st
from PIL import Image
from src.retrieval.search_engine import HistogramSearchEngine
from src.evidence.evidence_packager import build_evidence_packet

st.title("Hệ thống Truy xuất Ảnh Di sản Văn hóa Việt Nam")
engine = HistogramSearchEngine(
    "artifacts/features_histogram_512d.npy",
    "artifacts/image_ids.npy",
    "artifacts/metadata.db"
)

uploaded_file = st.file_uploader("Tải ảnh truy vấn lên", type=["jpg", "png"])
k = st.slider("Chọn số lượng K ảnh hiển thị", 5, 20, 10)
if uploaded_file and st.button("Tìm kiếm"):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
        tmp.write(uploaded_file.read())
        tmp_path = tmp.name
    results = engine.search(tmp_path, top_k=k)
    cols = st.columns(5)
    for i, res in enumerate(results):
        with cols[i % 5]:
            if os.path.exists(res["path"]):
                st.image(res["path"], use_container_width=True)
            st.caption(f"Khoảng cách: {res['score']:.3f}")
            st.markdown(f"**Chủ thể:** {res['subject']}")
            st.markdown(f"**Bối cảnh:** {res['desc']}")
    # Trinh dien goi bang chung truyen qua Model de Q&A
    packet = build_evidence_packet("Tim kiem thong tin di san lien quan", results)
    st.expander("Xem Gói Bằng Chứng (Evidence) truyền sang mô hình Q&A").json(packet)
```

---

### Bảng tóm tắt các lệnh chạy thực nghiệm theo thứ tự

| Thứ tự thực hiện | Lệnh trong Terminal / PowerShell | Mục đích thực hiện |
| :---: | :--- | :--- |
| **Bước 1** | `py SourceCode/preprocessing/prepare_metadata_db.py <catalog-dir> <output.db>` | Tạo bảng SQLite `metadata.db` tra cứu 2 câu hỏi đầu từ VQA JSON |
| **Bước 2** | `py src/features/build_index.py` | Tính 27.461 vector histogram 512 chiều và lưu ma trận `.npy` |
| **Bước 3** | `streamlit run app.py` | Mở giao diện web tìm kiếm và demo kết quả trực tiếp |
