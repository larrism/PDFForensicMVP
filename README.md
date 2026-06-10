# PDF Forensic MVP

Hệ thống phát hiện chỉnh sửa / giả mạo PDF chuyên cho chứng từ ngân hàng Việt Nam: **Uỷ nhiệm chi (UNC)**, **sao kê tài khoản**, **hoá đơn / biên lai chuyển khoản**.

## Tính năng

- **9 detector pipeline** chạy thuần Python — không cần Tesseract, không cần binary native (`pdfresurrect`, `qpdf`...).
- Phân tích **dưới 1 giây** cho mỗi PDF (≤ 50 trang text-based).
- FastAPI sync API, trả về danh sách `Flag` + verdict tổng hợp (`clean` / `review_required` / `high_risk`).
- Mỗi flag kèm `evidence` thô để audit / xem lại thủ công.

## Pipeline detector

Mỗi module trong `detectors/` export một hàm duy nhất:

```python
def detect(pdf_path: Path) -> list[Flag]: ...
```

- Không bao giờ raise — bắt mọi exception, trả `[]` + log.
- Nhận `Path` tuyệt đối đến file PDF.
- Mỗi `Flag` gồm: `id`, `severity` (`low|medium|high`), `detector`, `message` (tiếng Việt), `evidence` (dict).

Các tín hiệu chính được mô phỏng từ công cụ binary truyền thống:

| Công cụ gốc | Tín hiệu replicate bằng Python thuần |
|---|---|
| `pdfresurrect` | Đếm marker `%%EOF` trong raw bytes + xác thực chuỗi `/Prev` trong trailer |
| `qpdf --check` | Dùng `pypdf` kiểm tra xref table + đếm object hợp lệ |
| Tesseract OCR | Bỏ qua — chỉ làm việc với PDF text-based (đặc trưng UNC / sao kê VN) |

## Quickstart (local)

```bash
git clone <repo-url>
cd PDFForensicMVP

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt

python -m uvicorn app.main:app --reload --port 8080
```

Mở http://127.0.0.1:8080/docs để thử upload PDF.

## Demo & smoke test

```bash
# Sinh PDF mẫu (sạch + đã chỉnh sửa) vào demo_pdfs/
python tests/gen_demo_pdfs.py

# Chạy pipeline trên các file mẫu
python tests/test_pipeline.py
```

## Deploy

- **Railway**: xem [`RAILWAY_DEPLOY.md`](./RAILWAY_DEPLOY.md). `railway.toml` đã cấu hình `nixpacks` builder + healthcheck `/healthz`.
- **Docker**: `docker build -t pdf-forensic-mvp . && docker run -p 8080:8080 pdf-forensic-mvp`

## Kỳ vọng độ chính xác

Trên tập PDF ngân hàng Việt Nam (text-based UNC, sao kê, hoá đơn chuyển khoản):

- **Catch rate (recall)**: ~65–70% — bắt được phần lớn chỉnh sửa bằng công cụ phổ thông (Foxit, iLovePDF, Adobe Acrobat edit).
- **Precision**: ~85–90% — flag chủ yếu là tín hiệu cấu trúc, ít false positive trên PDF gốc do ngân hàng phát hành.

Các trường hợp **không** xử lý ở MVP:
- PDF scan thuần ảnh (cần OCR — ngoài scope).
- PDF đã in ra giấy rồi scan lại (mất toàn bộ metadata cấu trúc).
- Chỉnh sửa rồi flatten + re-save bằng công cụ chuyên nghiệp xoá sạch revision history.

## Cấu trúc thư mục

```
PDFForensicMVP/
├── app/
│   └── main.py              # FastAPI app, /analyze, /healthz
├── detectors/
│   ├── detect_eof_revisions.py
│   ├── detect_xref_integrity.py
│   ├── detect_incremental_updates.py
│   ├── detect_metadata_anomalies.py
│   ├── detect_font_inconsistency.py
│   ├── detect_text_overlay.py
│   ├── detect_image_tampering.py
│   ├── detect_signature_validity.py
│   └── detect_object_streams.py
├── tests/
│   ├── gen_demo_pdfs.py
│   └── test_pipeline.py
├── demo_pdfs/
├── Dockerfile
├── requirements.txt
├── railway.toml
└── README.md
```

