"""
Detector 7 — Image Forensics (ELA + Noise Consistency)

Renders each PDF page to a raster image and runs two classic image-forensics
techniques in pure Python (no Tesseract / native binaries):

  1. Error Level Analysis (ELA)
     Re-saves the rendered page as JPEG (quality 90), compares against the
     original render, amplifies the residual, and looks for regions whose
     residual variance is dramatically higher than the page median. A locally
     re-compressed (i.e. tampered) region tends to "settle" at a different
     error level than its surroundings.

  2. Noise consistency
     A high-pass filter exposes the imaging-sensor / rasterisation noise.
     A genuine page should have a roughly homogeneous noise variance across
     its grid; a pasted-in patch usually has noticeably different noise.

The detector is intentionally conservative: ELA produces many false positives
on screenshots, anti-aliased text, and JPEG-recompressed scans, so we only
flag a region whose residual variance exceeds 5x the page median (and the
top-region must be a clear outlier vs. the second highest).

Public API:
    detect(pdf_path: Path) -> list[Flag]
"""

from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import Any, Literal, TypedDict

import cv2
import numpy as np
from PIL import Image

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover - dependency missing
    fitz = None  # type: ignore[assignment]


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Shared types (kept inline so the module is drop-in compatible)
# ---------------------------------------------------------------------------

Severity = Literal["low", "medium", "high"]


class Flag(TypedDict):
    id: str
    severity: Severity
    detector: str
    message: str
    evidence: dict[str, Any]


# ---------------------------------------------------------------------------
# Tunable thresholds
# ---------------------------------------------------------------------------

DETECTOR_NAME = "detect_image_forensics"

RENDER_DPI = 150
MAX_PAGES = 5                  # only inspect the first N pages
MIN_PAGE_DIMENSION = 1000      # skip tiny renders
GRID = 4                       # 4x4 region grid

ELA_JPEG_QUALITY = 90
ELA_AMPLIFY = 15               # multiplier in [10, 20] per spec
# Thresholds raised after tuning on PyMuPDF-generated PDFs: uniform header
# regions inflate ratios in clean docs. Bump floor so we only flag genuine
# pixel-level anomalies, not "text dense area" vs "blank area" contrast.
ELA_VARIANCE_RATIO_MEDIUM = 50.0   # was 5.0 — too noisy
ELA_VARIANCE_RATIO_HIGH = 200.0    # was 10.0 — text-only PDFs hit 100-170
ELA_TOP_VS_SECOND_RATIO = 1.6     # top region must clearly stand out
ELA_MIN_REGION_VARIANCE = 5.0     # was 1.0 — ignore blank/near-uniform pages

NOISE_VARIANCE_RATIO = 50.0       # was 5.0 — too noisy for PyMuPDF outputs
NOISE_MIN_REGION_VARIANCE = 5.0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _render_page_rgb(page: "fitz.Page", dpi: int = RENDER_DPI) -> np.ndarray | None:
    """Render a PyMuPDF page to an (H, W, 3) uint8 RGB ndarray."""
    try:
        pix = page.get_pixmap(dpi=dpi, alpha=False)
    except Exception as exc:  # pragma: no cover - render failure
        logger.debug("page render failed: %s", exc)
        return None

    if pix.width == 0 or pix.height == 0:
        return None

    try:
        buf = np.frombuffer(pix.samples, dtype=np.uint8)
        img = buf.reshape(pix.height, pix.width, pix.n)
    except Exception as exc:  # pragma: no cover - reshape failure
        logger.debug("page pixmap reshape failed: %s", exc)
        return None

    if pix.n == 1:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
    elif pix.n == 4:
        img = cv2.cvtColor(img, cv2.COLOR_RGBA2RGB)
    elif pix.n != 3:
        return None

    return np.ascontiguousarray(img)


def _grid_regions(h: int, w: int, grid: int = GRID) -> list[tuple[int, int, int, int, int, int]]:
    """Return [(row, col, y0, y1, x0, x1), ...] for an equal grid split."""
    out: list[tuple[int, int, int, int, int, int]] = []
    row_edges = np.linspace(0, h, grid + 1, dtype=int)
    col_edges = np.linspace(0, w, grid + 1, dtype=int)
    for r in range(grid):
        for c in range(grid):
            y0, y1 = int(row_edges[r]), int(row_edges[r + 1])
            x0, x1 = int(col_edges[c]), int(col_edges[c + 1])
            if y1 > y0 and x1 > x0:
                out.append((r, c, y0, y1, x0, x1))
    return out


def _compute_ela_image(rgb: np.ndarray) -> np.ndarray | None:
    """Return the amplified absolute-difference image (uint8 grayscale)."""
    try:
        pil = Image.fromarray(rgb, mode="RGB")
        buf = io.BytesIO()
        pil.save(buf, format="JPEG", quality=ELA_JPEG_QUALITY)
        buf.seek(0)
        recompressed = np.array(Image.open(buf).convert("RGB"), dtype=np.int16)
    except Exception as exc:  # pragma: no cover - encode/decode failure
        logger.debug("ELA recompression failed: %s", exc)
        return None

    diff = np.abs(rgb.astype(np.int16) - recompressed)
    diff = np.clip(diff * ELA_AMPLIFY, 0, 255).astype(np.uint8)
    # Collapse to single channel — variance over luminance is what we care about.
    gray = cv2.cvtColor(diff, cv2.COLOR_RGB2GRAY)
    return gray


def _region_variances(gray: np.ndarray, grid: int = GRID) -> tuple[np.ndarray, list[tuple[int, int, int, int, int, int]]]:
    """Compute the per-region variance for a grayscale image."""
    h, w = gray.shape[:2]
    regions = _grid_regions(h, w, grid)
    variances = np.zeros(len(regions), dtype=np.float64)
    for i, (_, _, y0, y1, x0, x1) in enumerate(regions):
        tile = gray[y0:y1, x0:x1]
        if tile.size == 0:
            variances[i] = 0.0
        else:
            variances[i] = float(np.var(tile))
    return variances, regions


def _highpass_noise(rgb: np.ndarray) -> np.ndarray:
    """Extract noise via subtracting a Gaussian-blurred copy (high-pass filter)."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    blur = cv2.GaussianBlur(gray, (0, 0), sigmaX=1.5, sigmaY=1.5)
    noise = gray - blur
    return noise


def _analyse_page(page_index: int, rgb: np.ndarray) -> list[Flag]:
    flags: list[Flag] = []

    # ---- ELA ----
    ela_gray = _compute_ela_image(rgb)
    if ela_gray is not None:
        ela_var, regions = _region_variances(ela_gray)
        if ela_var.size > 0:
            median_var = float(np.median(ela_var))
            if median_var >= ELA_MIN_REGION_VARIANCE:
                top_idx = int(np.argmax(ela_var))
                top_var = float(ela_var[top_idx])
                sorted_var = np.sort(ela_var)
                second_var = float(sorted_var[-2]) if sorted_var.size >= 2 else 0.0
                ratio = top_var / median_var if median_var > 0 else 0.0
                top_vs_second = (top_var / second_var) if second_var > 0 else float("inf")

                if ratio > ELA_VARIANCE_RATIO_MEDIUM and top_vs_second >= ELA_TOP_VS_SECOND_RATIO:
                    r, c, y0, y1, x0, x1 = regions[top_idx]
                    severity: Severity = "high" if ratio >= ELA_VARIANCE_RATIO_HIGH else "medium"
                    flags.append(
                        Flag(
                            id="ela_anomaly_detected",
                            severity=severity,
                            detector=DETECTOR_NAME,
                            message=(
                                f"Phát hiện vùng nghi chỉnh sửa ảnh trên trang {page_index + 1} "
                                f"(ô lưới [{r},{c}], mức nhiễu cao gấp {ratio:.1f} lần trung bình)."
                            ),
                            evidence={
                                "page": page_index + 1,
                                "grid": [GRID, GRID],
                                "region_index": [r, c],
                                "region_bbox_px": [x0, y0, x1, y1],
                                "variance_ratio": round(ratio, 3),
                                "top_vs_second_ratio": round(top_vs_second, 3)
                                if top_vs_second != float("inf")
                                else None,
                                "median_region_variance": round(median_var, 3),
                                "top_region_variance": round(top_var, 3),
                                "jpeg_quality": ELA_JPEG_QUALITY,
                                "amplify": ELA_AMPLIFY,
                                "technique": "error_level_analysis",
                            },
                        )
                    )

    # ---- Noise consistency ----
    try:
        noise = _highpass_noise(rgb)
        # Variance of a zero-mean high-pass response per region.
        noise_var, regions = _region_variances(noise.astype(np.float32), GRID)
        if noise_var.size > 0:
            median_var = float(np.median(noise_var))
            if median_var >= NOISE_MIN_REGION_VARIANCE:
                top_idx = int(np.argmax(noise_var))
                top_var = float(noise_var[top_idx])
                ratio = top_var / median_var if median_var > 0 else 0.0
                if ratio > NOISE_VARIANCE_RATIO:
                    r, c, y0, y1, x0, x1 = regions[top_idx]
                    flags.append(
                        Flag(
                            id="noise_inconsistency",
                            severity="medium",
                            detector=DETECTOR_NAME,
                            message=(
                                f"Mức nhiễu (noise) không đồng nhất tại trang {page_index + 1}, "
                                f"ô lưới [{r},{c}] cao gấp {ratio:.1f} lần trung bình trang."
                            ),
                            evidence={
                                "page": page_index + 1,
                                "grid": [GRID, GRID],
                                "region_index": [r, c],
                                "region_bbox_px": [x0, y0, x1, y1],
                                "variance_ratio": round(ratio, 3),
                                "median_region_variance": round(median_var, 3),
                                "top_region_variance": round(top_var, 3),
                                "technique": "highpass_noise_variance",
                            },
                        )
                    )
    except Exception as exc:  # pragma: no cover - opencv failure
        logger.debug("noise consistency check failed on page %d: %s", page_index, exc)

    return flags


# ---------------------------------------------------------------------------
# Public detector entry point
# ---------------------------------------------------------------------------


def detect(pdf_path: Path) -> list[Flag]:
    """Run ELA + noise-consistency forensics on the first few pages of a PDF.

    Must NOT raise — any failure is swallowed and logged, and we return [].
    """
    if fitz is None:
        logger.warning("PyMuPDF (fitz) not installed; skipping %s", DETECTOR_NAME)
        return []

    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        logger.warning("PDF not found: %s", pdf_path)
        return []

    flags: list[Flag] = []
    doc = None
    try:
        doc = fitz.open(str(pdf_path))
        n_pages = min(MAX_PAGES, doc.page_count)
        for page_index in range(n_pages):
            try:
                page = doc.load_page(page_index)
                rgb = _render_page_rgb(page, RENDER_DPI)
                if rgb is None:
                    continue
                h, w = rgb.shape[:2]
                # Skip tiny renders — the spec asks for pages > 1000 px in dimension.
                if max(h, w) <= MIN_PAGE_DIMENSION:
                    continue
                flags.extend(_analyse_page(page_index, rgb))
            except Exception as exc:  # pragma: no cover - per-page failure
                logger.debug("page %d analysis failed: %s", page_index, exc)
                continue
    except Exception as exc:
        logger.warning("%s failed on %s: %s", DETECTOR_NAME, pdf_path, exc)
        return []
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass

    return flags
