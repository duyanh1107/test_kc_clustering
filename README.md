# KC Clustering pipeline

> Tài liệu bàn giao đầy đủ: [docs/REPRODUCE_PIPELINE.md](docs/REPRODUCE_PIPELINE.md)

Pipeline có thể kiểm tra từng artifact:

```text
PDF -> page text + extracted images -> Markdown + captions
    -> structured Knowledge Components (KC) + metadata + source page chunks
    -> embedding per KC -> K-Means + hierarchical clustering
```

## Cài đặt

Yêu cầu Python 3.11+ và `uv`:

```powershell
cd kc_clustering
uv sync
# Mở file .env và thay giá trị OPENAI_API_KEY
```

Tuỳ chọn model nằm trong `.env`. Mặc định dùng `gpt-4.1-mini` cho vision/KC và
`text-embedding-3-small` cho embedding. CLI tự động đọc `.env` trong thư mục hiện tại.

## Chạy

```powershell
uv run kc-pipeline data/1-AICB_Ngay_1.pdf
```

Chỉ kiểm tra bước PDF -> Markdown/images, không gọi API:

```powershell
uv run kc-pipeline data/1-AICB_Ngay_1.pdf --no-captions
```

Ấn định số cluster (nếu bỏ qua, pipeline thử silhouette score với `k=2..10`):

```powershell
uv run kc-pipeline data/1-AICB_Ngay_1.pdf --k 6
```

## Artifacts

Kết quả nằm ở `artifacts/<pdf-stem>/`:

- `document.md`: Markdown theo page, kèm link ảnh và caption.
- `pages.jsonl`: page chunks nguyên tử; giữ text, ảnh, caption và provenance.
- `images/`: ảnh được trích trực tiếp từ PDF.
- `knowledge_components.jsonl`: mỗi KC có description, learning objectives, prerequisites,
  keywords, difficulty, page numbers và toàn bộ source chunks liên quan.
- `embeddings.jsonl`: đúng text đã đưa vào embedding cùng vector và model name. Text này gồm
  description + metadata + text/caption của các page chunks liên quan.
- `clusters.json`: nhãn K-Means, nhãn hierarchical và linkage matrix để dựng dendrogram.
- `cluster_report.html`: báo cáo trực quan gồm Elbow, Silhouette và danh sách KC của hai phương pháp.

Clustering dùng vector đã L2-normalize. K-Means cố định `random_state=42`; hierarchical dùng
Ward linkage. `kc_id` được tạo ổn định từ title để dễ nối artifact giữa các bước.

## Lưu ý thiết kế

- PDF scan không có text layer sẽ hiện `No extractable text`. Muốn OCR, nên thêm một OCR adapter
  (Azure Document Intelligence, Google Document AI hoặc Tesseract) trước bước caption/KC.
- Một số PDF dùng cùng một ảnh nhiều lần; tên ảnh có page/index/hash nên không ghi đè.
- KC được ép theo JSON Schema và page number không tồn tại bị loại trước khi lưu.
- Với tài liệu lớn, nên chia Markdown theo chapter/page window và chạy KC extraction theo batch,
  sau đó thêm một bước deduplicate/merge toàn cục.
