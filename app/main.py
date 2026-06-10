"""FastAPI entrypoint for PDF Forensic MVP.

Receives a PDF upload, fans out to 9 detector modules, aggregates flags via
the combiner, and returns a verdict (clean / review_required / high_risk).

Design notes:
- Sync detectors are invoked sequentially. Each is isolated by try/except so
  a single misbehaving detector cannot poison the whole response.
- File bytes are buffered to a NamedTemporaryFile so detectors that need a
  Path (pymupdf, pypdf, pyHanko) can mmap directly. Cleanup is guaranteed.
- 20MB hard cap matches typical Vietnamese bank statements (sao kê / UNC).
"""

from __future__ import annotations

import hashlib
import logging
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

# Allow `from detectors import ...` when running `uvicorn app.main:app` from repo root.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from detectors import (  # noqa: E402  (sys.path tweak must happen first)
    detect_eof_revisions,
    detect_fonts,
    detect_image_forensics,
    detect_metadata,
    detect_object_anomalies,
    detect_producer_history,
    detect_signature,
    detect_text_anomalies,
    detect_xref_structure,
)
from app.combiner import combine_flags  # noqa: E402

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("pdf_forensic")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ALLOWED_MIME: set[str] = {
    "application/pdf",
    "application/x-pdf",
    "application/acrobat",
    "applications/vnd.pdf",
    "text/pdf",
    "text/x-pdf",
}
ALLOWED_EXTS: set[str] = {".pdf"}
MAX_BYTES: int = 20 * 1024 * 1024  # 20 MB
PDF_MAGIC: bytes = b"%PDF-"

# Detector pipeline — order matters only for log readability; flags are merged.
DETECTORS = [
    detect_eof_revisions,
    detect_metadata,
    detect_fonts,
    detect_text_anomalies,
    detect_xref_structure,
    detect_signature,
    detect_image_forensics,
    detect_object_anomalies,
    detect_producer_history,
]

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="PDF Forensic MVP",
    version="0.1.0",
    description=(
        "Phát hiện dấu hiệu chỉnh sửa PDF cho chứng từ ngân hàng Việt Nam "
        "(UNC, sao kê, hoá đơn). Pure Python, sub-second."
    ),
)

# Permissive CORS — MVP is meant to be embedded in internal tools / notebooks.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _looks_like_pdf(content: bytes, filename: str | None, content_type: str | None) -> bool:
    """Defence-in-depth check: trust magic bytes over the client-declared MIME."""
    if content[:5] == PDF_MAGIC:
        return True
    if filename and Path(filename).suffix.lower() in ALLOWED_EXTS:
        return True
    if content_type and content_type.lower() in ALLOWED_MIME:
        return True
    return False


def _run_pipeline(tmp_path: Path) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Run all detectors, returning (flags, per-detector timing in ms)."""
    all_flags: list[dict[str, Any]] = []
    timings: dict[str, int] = {}

    for detector in DETECTORS:
        name = detector.__name__.split(".")[-1]
        t0 = time.perf_counter()
        try:
            flags = detector.detect(tmp_path) or []
            if not isinstance(flags, list):
                logger.warning("[%s] returned non-list %r — coercing to []", name, type(flags))
                flags = []
            all_flags.extend(flags)
        except Exception as exc:  # detectors MUST NOT throw, but belt-and-suspenders
            logger.exception("[%s] raised unexpectedly: %s", name, exc)
        finally:
            timings[name] = int((time.perf_counter() - t0) * 1000)

    return all_flags, timings


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/healthz")
def healthz() -> dict[str, Any]:
    """Liveness probe."""
    return {
        "status": "ok",
        "service": "pdf-forensic-mvp",
        "version": app.version,
        "detectors": [d.__name__.split(".")[-1] for d in DETECTORS],
    }


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "PDF Forensic MVP",
        "docs": "/docs",
        "health": "/healthz",
        "analyze": "POST /analyze (multipart: pdf=<file>)",
    }


@app.post("/analyze")
async def analyze(pdf: UploadFile = File(...)) -> dict[str, Any]:
    """Analyze a single PDF and return aggregated forensic verdict.

    Request: multipart/form-data with field name `pdf`.
    Response: JSON document with flags + verdict + execution timing.
    """
    # ---- Validate filename / extension early (cheap reject) -----------------
    if not pdf.filename:
        raise HTTPException(status_code=400, detail="Thiếu tên file.")

    # ---- Read bytes with size guard -----------------------------------------
    content = await pdf.read()
    size = len(content)
    if size == 0:
        raise HTTPException(status_code=400, detail="File rỗng.")
    if size > MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File quá lớn ({size / 1024 / 1024:.1f}MB > {MAX_BYTES // 1024 // 1024}MB).",
        )

    # ---- Confirm this is really a PDF ---------------------------------------
    if not _looks_like_pdf(content, pdf.filename, pdf.content_type):
        raise HTTPException(
            status_code=415,
            detail="File phải là PDF (magic bytes %PDF- không khớp).",
        )

    file_hash = hashlib.sha256(content).hexdigest()

    # ---- Persist to a temp file (detectors need a Path) ---------------------
    tmp_fd, tmp_name = tempfile.mkstemp(suffix=".pdf", prefix="pdfforensic_")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(tmp_fd, "wb") as fh:
            fh.write(content)

        # ---- Run pipeline ---------------------------------------------------
        t_start = time.perf_counter()
        all_flags, timings = _run_pipeline(tmp_path)
        try:
            verdict = combine_flags(all_flags)
        except Exception as exc:
            logger.exception("combiner failed: %s", exc)
            verdict = {
                "verdict": "review_required",
                "score": 50,
                "summary": "Không thể tổng hợp tín hiệu — cần rà soát thủ công.",
            }
        elapsed_ms = int((time.perf_counter() - t_start) * 1000)

        logger.info(
            "analyzed file=%s size=%d flags=%d verdict=%s elapsed_ms=%d",
            pdf.filename, size, len(all_flags), verdict.get("verdict"), elapsed_ms,
        )

        return {
            "filename": pdf.filename,
            "file_hash_sha256": file_hash,
            "size_bytes": size,
            "flags": all_flags,
            "verdict": verdict.get("verdict", "review_required"),
            "verdict_score": verdict.get("score", 0),
            "summary": verdict.get("summary", ""),
            "execution_ms": elapsed_ms,
            "detector_timings_ms": timings,
        }
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception as exc:
            logger.warning("failed to unlink temp file %s: %s", tmp_path, exc)
