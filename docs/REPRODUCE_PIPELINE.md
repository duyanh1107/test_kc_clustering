# Reproduce: PDF → Knowledge Components → Clustering

Tài liệu này giúp một thành viên mới chạy lại toàn bộ pipeline từ PDF nguồn đến báo cáo
K-Means và Hierarchical. Các lệnh bên dưới dùng PowerShell trên Windows và chạy từ thư mục
`kc_clustering`.

## 1. Pipeline tạo ra gì?

```text
data/*.pdf
  │
  ├─ PyMuPDF: text theo trang + ảnh chuẩn hóa PNG
  │
  ├─ Vision LLM: caption từng ảnh
  │
  ├─ Markdown + pages.jsonl (provenance theo trang)
  │
  ├─ LLM Structured Output: KC + description + metadata + source chunks
  │
  ├─ Embedding: metadata + description + text/caption nguồn
  │
  ├─ L2 normalization
  │
  ├─ K-Means + Ward Hierarchical
  │
  └─ clusters.json + cluster_report.html
```

Mỗi KC có thể truy ngược về trang PDF và ảnh/caption liên quan. Pipeline không chỉ embedding
description; chuỗi embedding còn chứa learning objectives, prerequisites, keywords, difficulty
và evidence từ các page chunks.

## 2. Yêu cầu

- Windows PowerShell.
- [`uv`](https://docs.astral.sh/uv/) trên `PATH`.
- Python 3.11 trở lên. `uv` sẽ quản lý virtual environment.
- OpenAI API key có quyền dùng model vision/text và embedding.
- Kết nối Internet ở các stage gọi API.

Không cần cài Python packages bằng tay. `uv.lock` đã khóa dependency versions dùng để tái tạo
môi trường.

## 3. Thiết lập từ repo sạch

```powershell
cd C:\path\to\repo\kc_clustering
uv sync --locked
Copy-Item .env.example .env
```

Mở `.env` và điền:

```dotenv
OPENAI_API_KEY=sk-...
KC_LLM_MODEL=gpt-4.1-mini
KC_EMBEDDING_MODEL=text-embedding-3-small
```

Không commit `.env`. File này đã được ignore; chỉ `.env.example` được chia sẻ.

Kiểm tra cài đặt:

```powershell
uv run kc-pipeline --help
uv run --with pytest pytest -q
```

Kết quả test kỳ vọng hiện tại: `1 passed`.

## 4. Smoke test không gửi dữ liệu ra ngoài

Lệnh này chỉ trích text và ảnh local, không gọi OpenAI:

```powershell
uv run kc-pipeline data/1-AICB_Ngay_1.pdf --no-captions
```

Kỳ vọng với PDF mẫu hiện tại:

- 78 page records trong `pages.jsonl`;
- 78 page markers trong `document.md`;
- 93 image references;
- không có image path bị thiếu.

Lưu ý: caption trong smoke test là placeholder `Image extracted; captioning disabled.`. Không dùng
artifact này làm kết quả phân tích cuối.

## 5. Chạy full pipeline

Chạy với lựa chọn số cluster tự động:

```powershell
uv run kc-pipeline data/1-AICB_Ngay_1.pdf
```

Hoặc chỉ định số cluster để so sánh một giả thuyết, ví dụ `k=6`:

```powershell
uv run kc-pipeline data/1-AICB_Ngay_1.pdf --k 6
```

Đổi thư mục output hoặc model ngay trên command line:

```powershell
uv run kc-pipeline data/1-AICB_Ngay_1.pdf `
  --output artifacts-experiment `
  --llm-model gpt-4.1-mini `
  --embedding-model text-embedding-3-small
```

Full run gửi text và ảnh PDF tới OpenAI. Chỉ chạy khi chủ sở hữu dữ liệu cho phép. Không đưa
PDF nhạy cảm hoặc bí mật vào pipeline nếu chưa có phê duyệt phù hợp.

Pipeline hiện chạy caption tuần tự và không resume giữa chừng. Nếu bị dừng, lần chạy sau sẽ tạo
lại captions và có thể phát sinh API cost lần nữa. Không chạy đồng thời hai process vào cùng một
`--output`.

## 6. Các stage và code phụ trách

### Stage A — PDF sang Markdown

Code: `src/kc_pipeline/pdf_to_markdown.py`

1. PyMuPDF đọc text layer theo từng trang.
2. Trích từng embedded image.
3. Chuyển ảnh PDF-native, gồm JPEG2000/JPX và CMYK, sang PNG.
4. Gọi vision model với ảnh và tối đa 3.000 ký tự context của trang.
5. Viết `document.md` và một record/trang vào `pages.jsonl`.

PDF scan không có text layer chưa được OCR. Khi đó Markdown chứa `[No extractable text]`; cần thêm
OCR adapter trước khi dùng pipeline cho tài liệu scan.

### Stage B — Knowledge Components

Code: `src/kc_pipeline/openai_service.py` và `kc_extraction.py`

LLM nhận toàn bộ Markdown và trả Structured Output theo JSON Schema. Một KC gồm:

```json
{
  "kc_id": "kc_<stable-title-hash>",
  "title": "...",
  "description": "...",
  "learning_objectives": ["..."],
  "prerequisites": ["..."],
  "keywords": ["..."],
  "difficulty": "introductory | intermediate | advanced",
  "page_numbers": [1, 2],
  "chunks": [{"page_number": 1, "text": "...", "images": []}]
}
```

Page number không tồn tại bị loại trước khi lưu. `kc_id` là SHA-1 rút gọn từ normalized title;
nếu LLM đổi title thì ID cũng đổi.

### Stage C — Embeddings

Code: hàm `embedding_text` trong `kc_extraction.py` và `OpenAIService.embed`.

Mỗi vector tương ứng đúng một KC. `embeddings.jsonl` lưu cả chuỗi input và vector để audit.
API được gọi theo batch, mặc định tối đa 100 KC/request.

### Stage D — Clustering và model selection

Code: `src/kc_pipeline/clustering.py`.

- Vector được L2-normalize trước khi cluster.
- K-Means dùng `random_state=42`, `n_init=20`.
- Nếu không truyền `--k`, pipeline thử `k=2..min(10, n-1)` và chọn silhouette score cao nhất.
- Elbow/WCSS được tính cho `k=1..min(10, n)` để chẩn đoán, không phải tiêu chí tự động.
- Hierarchical dùng Ward linkage và cắt cây theo cùng số cluster với K-Means.
- `hierarchical_linkage` được lưu để có thể dựng dendrogram đầy đủ.

Ở lần chạy đã kiểm tra với PDF mẫu, pipeline tạo 45 KC, chọn `k=9`; silhouette của `k=9` là
`0.2578`, cao hơn `k=8` (`0.2489`) và `k=10` (`0.2470`). Đây là snapshot tham khảo, không phải
assertion cố định cho mọi lần chạy LLM.

### Stage E — Report

Code: `src/kc_pipeline/reporting.py`.

Mở file sau bằng browser:

```powershell
Start-Process artifacts\1-AICB_Ngay_1\cluster_report.html
```

Report có Elbow chart, Silhouette chart và hai danh sách cluster đặt cạnh nhau. Số nhãn cluster
chỉ là ID; `K-Means cluster 1` không nhất thiết tương ứng `Hierarchical cluster 1`.

## 7. Artifact contract

Output mặc định: `artifacts/<pdf-stem>/`.

| Artifact | Vai trò | Có thể tái tạo từ |
|---|---|---|
| `images/*.png` | Ảnh đã chuẩn hóa | PDF |
| `document.md` | Văn bản và caption theo trang | PDF + vision LLM |
| `pages.jsonl` | Chunks/provenance theo trang | PDF + vision LLM |
| `knowledge_components.jsonl` | KC, metadata và chunks liên quan | Markdown + KC LLM |
| `embeddings.jsonl` | Input embedding, model và vector | KC artifact + embedding API |
| `clusters.json` | k, diagnostics, labels và linkage matrix | Embeddings |
| `cluster_report.html` | Báo cáo có thể mở trực tiếp | KC + clusters |

`clusters.json` có các trường chính:

```json
{
  "k": 9,
  "selection_method": "maximum_silhouette_score",
  "diagnostics": [{"k": 1, "inertia": 18.16, "silhouette": null}],
  "items": [{
    "kc_id": "kc_...",
    "title": "...",
    "kmeans_cluster": 0,
    "hierarchical_cluster": 8
  }],
  "hierarchical_linkage": []
}
```

## 8. Reproducibility và giới hạn

Có hai mức tái lập khác nhau:

1. **Tái lập môi trường/thuật toán:** `uv.lock`, fixed random seed và artifact contracts giúp phần
   local tái lập tốt khi input embeddings giống nhau.
2. **Tái lập tuyệt đối output LLM:** không được đảm bảo. Model alias/API có thể được cập nhật và
   caption/title/KC có thể thay đổi giữa hai lần chạy. Việc này có thể đổi `kc_id`, vector, k tối ưu
   và cluster membership.

Để audit một run, giữ lại cả thư mục artifact, model names, `uv.lock`, commit SHA và ngày chạy.
Để so sánh thuật toán cluster mà không phát sinh API call mới, dùng lại `embeddings.jsonl` thay vì
chạy lại từ PDF.

## 9. Troubleshooting

### `Set OPENAI_API_KEY`

Chạy command từ thư mục `kc_clustering`, kiểm tra `.env` có đúng tên và key nằm ngay sau dấu `=`.

### `unsupported image format`

Code hiện chuẩn hóa mọi embedded image thành PNG. Nếu gặp lại, xác nhận đang dùng phiên bản mới
của `pdf_to_markdown.py` và chạy `uv sync --locked`.

### Tiếng Việt bị lỗi trong PowerShell

File được ghi UTF-8. Đọc bằng:

```powershell
Get-Content -Encoding UTF8 artifacts\1-AICB_Ngay_1\document.md
```

### `No extractable text`

PDF là scan hoặc font encoding không có text layer. Thêm OCR trước Stage A; vision caption không
thay thế OCR toàn trang.

### Elbow không rõ

Điều này bình thường khi semantic clusters chồng lấn. Xem đồng thời Silhouette, nội dung KC và
độ hữu ích chuyên môn. Không chọn k chỉ vì đường inertia luôn giảm.

### Run bị dừng giữa captioning

Pipeline chưa có cache/resume cho API responses. Xóa output thử nghiệm nếu cần tránh trộn artifact,
sau đó chạy lại vào một `--output` mới và dự trù API cost.

## 10. Checklist bàn giao

- [ ] `uv sync --locked` thành công.
- [ ] `.env` tồn tại local và không được commit.
- [ ] `uv run --with pytest pytest -q` pass.
- [ ] Chủ sở hữu tài liệu đồng ý gửi PDF tới API.
- [ ] Full command kết thúc đủ `[1/4]` đến `[4/4]` và `[report]`.
- [ ] `knowledge_components.jsonl` không rỗng.
- [ ] Số dòng `embeddings.jsonl` bằng số dòng `knowledge_components.jsonl`.
- [ ] `clusters.json` có cùng số `items`.
- [ ] Mở được `cluster_report.html` và kiểm tra Elbow/Silhouette.
- [ ] Lưu model names, commit SHA, ngày chạy và artifacts cho run cần audit.
