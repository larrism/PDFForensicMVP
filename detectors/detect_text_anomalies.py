"""
Detector 4 — Text positioning anomalies.

Looks for layout-level signals that numbers / currency values may have been
re-positioned, deleted, or pasted over the original content stream:

  a) Vertical baseline drift between spans on the same visual line
  b) Large horizontal whitespace gaps in the middle of numeric values
  c) Overlapping span bounding boxes on the same line
  d) Inconsistent intra-number character spacing vs. font advance metrics

Pure pymupdf — no OCR, no native binaries. Each suspicious finding becomes a
Flag with page + bbox evidence so a human reviewer can replay the signal.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Iterable, Literal, TypedDict

import fitz  # pymupdf

log = logging.getLogger(__name__)

Severity = Literal["low", "medium", "high"]


class Flag(TypedDict):
    id: str
    severity: Severity
    detector: str
    message: str
    evidence: dict[str, Any]


DETECTOR_NAME = "detect_text_anomalies"

# ---------------------------------------------------------------------------
# Heuristic thresholds (tuned for typical A4 banking statements at 72 dpi).
# ---------------------------------------------------------------------------

# Spans on the same visual line are expected to share a Y baseline within
# this tolerance. Anything beyond TOLERANCE_PX_OK is the "normal noise" band;
# anything beyond DRIFT_PX_SUSPICIOUS is treated as a re-positioning signal.
TOLERANCE_PX_OK = 2.0
DRIFT_PX_SUSPICIOUS = 5.0

# Horizontal gap inside what looks like a single numeric token. Banking
# layouts rarely insert > 50px of whitespace in the middle of a number.
GAP_PX_SUSPICIOUS = 50.0

# Bounding-box overlap (in points) treated as "text pasted on top of text".
# Tiny sub-pixel overlaps from kerning are ignored.
OVERLAP_PX_MIN = 1.5

# Character-width drift vs. the font's average advance for that span.
# 20% drift is the spec threshold; we keep a small floor to avoid divide-by-
# near-zero on very small font sizes.
CHAR_WIDTH_DRIFT_RATIO = 0.20
MIN_FONT_SIZE = 4.0

# Currency markers — lines mentioning these get a one-step severity bump
# because they are the high-value targets for tampering.
CURRENCY_TOKENS = ("VND", "vnd", "đ", "Đ", "USD", "usd", "EUR", "eur")

# A "numeric value" for gap / spacing checks: digits + thousands separators
# (comma, dot, space, NBSP) and an optional trailing decimal block. We also
# accept a trailing currency suffix glued to the number.
NUMERIC_TOKEN_RE = re.compile(r"^[\d., \s]+(?:VND|USD|EUR|đ|Đ)?$")
DIGIT_RE = re.compile(r"\d")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _bbox_round(bbox: Iterable[float]) -> list[float]:
    """Round a bbox to 2 decimals for compact, stable JSON evidence."""
    return [round(float(v), 2) for v in bbox]


def _bump_for_currency(base: Severity, line_text: str) -> Severity:
    """If the line mentions a currency, escalate severity by one notch."""
    if not any(tok in line_text for tok in CURRENCY_TOKENS):
        return base
    if base == "low":
        return "medium"
    if base == "medium":
        return "high"
    return "high"


def _line_text(spans: list[dict[str, Any]]) -> str:
    return "".join(s.get("text", "") for s in spans)


def _span_baseline(span: dict[str, Any]) -> float:
    """Use the bottom of the bbox as a proxy baseline (pymupdf gives no true
    baseline for dict mode, but bbox bottom is stable per-font-size)."""
    return float(span["bbox"][3])


def _bbox_overlap_x(a: list[float], b: list[float]) -> float:
    """Horizontal overlap in points between two bboxes; 0 if disjoint."""
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0]))


def _bbox_overlap_y(a: list[float], b: list[float]) -> float:
    return max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


# ---------------------------------------------------------------------------
# Sub-checks. Each returns a list of Flags.
# ---------------------------------------------------------------------------


def _check_baseline_drift(
    page_idx: int, line_idx: int, spans: list[dict[str, Any]]
) -> list[Flag]:
    """(a) Vertical alignment drift between spans on the same line."""
    if len(spans) < 2:
        return []

    baselines = [_span_baseline(s) for s in spans]
    median = sorted(baselines)[len(baselines) // 2]
    flags: list[Flag] = []
    line_text = _line_text(spans)

    for span, baseline in zip(spans, baselines):
        drift = abs(baseline - median)
        if drift <= DRIFT_PX_SUSPICIOUS:
            continue
        # Skip pure whitespace spans — they often carry zero-height bboxes.
        text = span.get("text", "")
        if not text.strip():
            continue
        severity: Severity = "medium" if drift < 2 * DRIFT_PX_SUSPICIOUS else "high"
        severity = _bump_for_currency(severity, line_text)
        flags.append(
            Flag(
                id="baseline_drift",
                severity=severity,
                detector=DETECTOR_NAME,
                message=(
                    f"Trang {page_idx + 1}: dòng chữ '{text.strip()[:40]}' "
                    f"lệch đường cơ sở {drift:.1f}px so với các span cùng dòng "
                    "(nghi vấn số liệu bị dịch chuyển)."
                ),
                evidence={
                    "page": page_idx + 1,
                    "line_index": line_idx,
                    "span_text": text,
                    "span_bbox": _bbox_round(span["bbox"]),
                    "baseline_y": round(baseline, 2),
                    "median_baseline_y": round(median, 2),
                    "drift_px": round(drift, 2),
                    "tolerance_px": TOLERANCE_PX_OK,
                    "line_text": line_text,
                },
            )
        )
    return flags


def _check_whitespace_gap(
    page_idx: int, line_idx: int, spans: list[dict[str, Any]]
) -> list[Flag]:
    """(b) Large horizontal whitespace gap in the middle of a numeric value."""
    flags: list[Flag] = []
    line_text = _line_text(spans)

    # Sort spans left-to-right; gap detection only makes sense in reading order.
    ordered = sorted(spans, key=lambda s: float(s["bbox"][0]))
    for prev, curr in zip(ordered, ordered[1:]):
        prev_text = prev.get("text", "")
        curr_text = curr.get("text", "")
        if not prev_text or not curr_text:
            continue
        # Both sides must contain digits for the gap to look like a number-split.
        if not (DIGIT_RE.search(prev_text) and DIGIT_RE.search(curr_text)):
            continue
        gap = float(curr["bbox"][0]) - float(prev["bbox"][2])
        if gap <= GAP_PX_SUSPICIOUS:
            continue
        # Ignore obvious column gaps: if either side already looks like a
        # complete numeric token (ends with currency or has decimals), the gap
        # is probably a column boundary, not a digit deletion.
        joined = (prev_text + curr_text).strip()
        if not NUMERIC_TOKEN_RE.match(joined.replace(" ", "")):
            continue
        severity: Severity = "medium"
        severity = _bump_for_currency(severity, line_text)
        flags.append(
            Flag(
                id="numeric_gap",
                severity=severity,
                detector=DETECTOR_NAME,
                message=(
                    f"Trang {page_idx + 1}: khoảng trắng {gap:.1f}px giữa "
                    f"'{prev_text.strip()}' và '{curr_text.strip()}' "
                    "(nghi vấn xoá chữ số)."
                ),
                evidence={
                    "page": page_idx + 1,
                    "line_index": line_idx,
                    "left_text": prev_text,
                    "right_text": curr_text,
                    "left_bbox": _bbox_round(prev["bbox"]),
                    "right_bbox": _bbox_round(curr["bbox"]),
                    "gap_px": round(gap, 2),
                    "gap_threshold_px": GAP_PX_SUSPICIOUS,
                    "line_text": line_text,
                },
            )
        )
    return flags


def _check_overlapping_spans(
    page_idx: int, line_idx: int, spans: list[dict[str, Any]]
) -> list[Flag]:
    """(c) Two spans on the same line with overlapping bboxes — strong signal
    that text has been pasted over the original content."""
    flags: list[Flag] = []
    line_text = _line_text(spans)
    for i, a in enumerate(spans):
        for b in spans[i + 1 :]:
            a_text = a.get("text", "")
            b_text = b.get("text", "")
            if not a_text.strip() or not b_text.strip():
                continue
            a_bb = list(a["bbox"])
            b_bb = list(b["bbox"])
            ox = _bbox_overlap_x(a_bb, b_bb)
            oy = _bbox_overlap_y(a_bb, b_bb)
            if ox < OVERLAP_PX_MIN or oy < OVERLAP_PX_MIN:
                continue
            severity: Severity = "high"
            severity = _bump_for_currency(severity, line_text)
            flags.append(
                Flag(
                    id="overlapping_spans",
                    severity=severity,
                    detector=DETECTOR_NAME,
                    message=(
                        f"Trang {page_idx + 1}: hai đoạn chữ chồng lên nhau "
                        f"('{a_text.strip()[:25]}' ∩ '{b_text.strip()[:25]}') "
                        "— dấu hiệu chữ được dán đè."
                    ),
                    evidence={
                        "page": page_idx + 1,
                        "line_index": line_idx,
                        "span_a_text": a_text,
                        "span_b_text": b_text,
                        "span_a_bbox": _bbox_round(a_bb),
                        "span_b_bbox": _bbox_round(b_bb),
                        "overlap_x_px": round(ox, 2),
                        "overlap_y_px": round(oy, 2),
                        "line_text": line_text,
                    },
                )
            )
    return flags


def _check_char_spacing(
    page_idx: int, line_idx: int, spans: list[dict[str, Any]]
) -> list[Flag]:
    """(d) Inconsistent character spacing within a single numeric span.

    pymupdf does not give per-glyph positions in dict mode, but it gives the
    span bbox + the rendered text + the font size. Effective avg char width =
    bbox_width / len(text). We compare that against a font-derived expected
    advance (≈ 0.5 * font_size for digit-heavy strings in proportional fonts,
    closer to 0.6 in monospaced). A >20% deviation on a digits-only span is
    the spec's anomaly threshold.
    """
    flags: list[Flag] = []
    line_text = _line_text(spans)
    for span in spans:
        text = span.get("text", "")
        stripped = text.strip()
        if len(stripped) < 4:
            continue
        # Only inspect spans that look like a pure number (digits + separators).
        compact = stripped.replace(" ", "").replace(" ", "")
        if not NUMERIC_TOKEN_RE.match(compact):
            continue
        if not DIGIT_RE.search(stripped):
            continue
        font_size = float(span.get("size", 0.0))
        if font_size < MIN_FONT_SIZE:
            continue
        bbox = list(span["bbox"])
        width = bbox[2] - bbox[0]
        if width <= 0:
            continue
        avg_char_width = width / len(text)
        # Heuristic expected advance: 0.50 * font_size for digits in most
        # serif/sans banking fonts. Use a generous window before flagging.
        expected = 0.50 * font_size
        drift = abs(avg_char_width - expected) / expected
        if drift <= CHAR_WIDTH_DRIFT_RATIO:
            continue
        severity: Severity = "low" if drift < 2 * CHAR_WIDTH_DRIFT_RATIO else "medium"
        severity = _bump_for_currency(severity, line_text)
        flags.append(
            Flag(
                id="char_spacing_drift",
                severity=severity,
                detector=DETECTOR_NAME,
                message=(
                    f"Trang {page_idx + 1}: độ rộng ký tự trong số "
                    f"'{stripped[:30]}' lệch {drift * 100:.0f}% so với "
                    "font metric (nghi vấn chỉnh sửa số liệu)."
                ),
                evidence={
                    "page": page_idx + 1,
                    "line_index": line_idx,
                    "span_text": text,
                    "span_bbox": _bbox_round(bbox),
                    "font": span.get("font"),
                    "font_size": round(font_size, 2),
                    "avg_char_width_px": round(avg_char_width, 2),
                    "expected_char_width_px": round(expected, 2),
                    "drift_ratio": round(drift, 3),
                    "drift_threshold": CHAR_WIDTH_DRIFT_RATIO,
                    "line_text": line_text,
                },
            )
        )
    return flags


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def detect(pdf_path: Path) -> list[Flag]:
    """Return a list of text-positioning anomaly flags.

    Never raises: any unexpected failure is swallowed + logged and an empty
    list is returned, so the pipeline can continue with the other detectors.
    """
    flags: list[Flag] = []
    doc: fitz.Document | None = None
    try:
        doc = fitz.open(str(pdf_path))
        for page_idx, page in enumerate(doc):
            try:
                page_dict = page.get_text("dict")
            except Exception as exc:  # noqa: BLE001 — never break the pipeline
                log.warning(
                    "detect_text_anomalies: get_text failed on page %d of %s: %s",
                    page_idx + 1,
                    pdf_path,
                    exc,
                )
                continue

            line_counter = 0
            for block in page_dict.get("blocks", []):
                # block type 0 = text; 1 = image — only text has "lines".
                if block.get("type", 0) != 0:
                    continue
                for line in block.get("lines", []):
                    spans = [s for s in line.get("spans", []) if s.get("text", "")]
                    if not spans:
                        continue
                    flags.extend(_check_baseline_drift(page_idx, line_counter, spans))
                    flags.extend(_check_whitespace_gap(page_idx, line_counter, spans))
                    flags.extend(
                        _check_overlapping_spans(page_idx, line_counter, spans)
                    )
                    flags.extend(_check_char_spacing(page_idx, line_counter, spans))
                    line_counter += 1
    except Exception as exc:  # noqa: BLE001 — contract: never throw
        log.exception(
            "detect_text_anomalies: failed to analyse %s: %s", pdf_path, exc
        )
        return []
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:  # noqa: BLE001
                pass
    return flags
