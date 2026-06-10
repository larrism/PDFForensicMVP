"""
Detector 2 — PDF metadata analysis for forgery signals.

Extracts producer / creator / dates and checks for:
  - Producer drift (Creator ≠ Producer family)
  - Known editor tools used on what claims to be a bank document
  - Modification timestamp newer than creation timestamp
  - Missing / empty producer field
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal, TypedDict

try:
    import fitz  # PyMuPDF
except Exception:  # pragma: no cover - import guard
    fitz = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

Severity = Literal["low", "medium", "high"]


class Flag(TypedDict):
    id: str
    severity: Severity
    detector: str
    message: str
    evidence: dict[str, Any]


DETECTOR_NAME = "detect_metadata"

# --- Whitelists / blacklists ----------------------------------------------

# Substrings (case-insensitive) that legitimate bank PDFs commonly contain
# in their /Producer field. Match is substring-based to tolerate version
# suffixes like "iText 7.1.15" or "Crystal Reports 2020".
KNOWN_BANK_PRODUCERS: tuple[str, ...] = (
    "itext",
    "itextsharp",
    "jasperreports",
    "jasper reports",
    "apache fop",
    " fop ",
    "reportlab",
    "crystal reports",
    "adobe livecycle",
    "livecycle",
    "vpbank",
    "vietcombank",
    "techcombank",
    "mbbank",
    "mb bank",
)

# Substrings that strongly suggest the PDF passed through an interactive
# editor — a red flag for documents claiming to be bank-issued.
KNOWN_EDITOR_PRODUCERS: tuple[str, ...] = (
    "foxit phantompdf",
    "foxit editor",
    "foxit pdf editor",
    "foxit",
    "adobe acrobat",
    "acrobat pro",
    "acrobat dc",
    "pdfescape",
    "sejda",
    "ilovepdf",
    "smallpdf",
    "nitro pro",
    "nitro pdf",
    "pdf-xchange",
    "libreoffice",
    "openoffice",
    "microsoft word",
    "microsoft\xae word",
    "word for",
)


def _norm(s: Any) -> str:
    """Lowercased, stripped string for case-insensitive matching."""
    if not s:
        return ""
    try:
        return str(s).strip().lower()
    except Exception:
        return ""


def _matches_any(value: str, needles: tuple[str, ...]) -> str | None:
    """Return the first needle that occurs in value, else None."""
    if not value:
        return None
    for n in needles:
        if n and n in value:
            return n
    return None


def _producer_family(value: str) -> str | None:
    """
    Reduce a producer/creator string to a coarse 'family' token so that
    'Acrobat 11' and 'Adobe Acrobat Pro DC' both map to 'acrobat', while
    'iText 7.1.15' maps to 'itext'. Used for drift comparison only.
    """
    v = _norm(value)
    if not v:
        return None
    families = (
        ("foxit", "foxit"),
        ("acrobat", "acrobat"),
        ("adobe livecycle", "livecycle"),
        ("livecycle", "livecycle"),
        ("adobe pdf library", "adobe"),
        ("adobe", "adobe"),
        ("itextsharp", "itext"),
        ("itext", "itext"),
        ("jasper", "jasper"),
        ("reportlab", "reportlab"),
        ("crystal reports", "crystal"),
        ("fop", "fop"),
        ("pdfescape", "pdfescape"),
        ("sejda", "sejda"),
        ("ilovepdf", "ilovepdf"),
        ("smallpdf", "smallpdf"),
        ("nitro", "nitro"),
        ("pdf-xchange", "pdfxchange"),
        ("libreoffice", "libreoffice"),
        ("openoffice", "openoffice"),
        ("microsoft word", "word"),
        ("word", "word"),
        ("chrome", "chromium"),
        ("chromium", "chromium"),
        ("skia", "chromium"),
        ("quartz", "quartz"),
        ("ghostscript", "ghostscript"),
        ("wkhtmltopdf", "wkhtmltopdf"),
        ("tcpdf", "tcpdf"),
        ("mpdf", "mpdf"),
        ("dompdf", "dompdf"),
    )
    for needle, family in families:
        if needle in v:
            return family
    # Fallback: first alphabetic token
    m = re.search(r"[a-zA-Z]+", v)
    return m.group(0).lower() if m else None


# --- Date parsing ----------------------------------------------------------

_PDF_DATE_RE = re.compile(
    r"""
    ^D?:?                       # optional leading D:
    (?P<Y>\d{4})
    (?P<M>\d{2})?
    (?P<D>\d{2})?
    (?P<h>\d{2})?
    (?P<m>\d{2})?
    (?P<s>\d{2})?
    (?P<tz>Z|[+\-]\d{2}'?\d{0,2}'?)?
    $
    """,
    re.VERBOSE,
)


def _parse_pdf_date(raw: Any) -> datetime | None:
    """
    Parse a PDF date string like 'D:20231015093012+07'00'' into a naive
    datetime (timezone-aware comparisons are not required here — we only
    need ordering with ~minute precision).
    """
    if not raw:
        return None
    s = str(raw).strip()
    if not s:
        return None
    m = _PDF_DATE_RE.match(s)
    if not m:
        return None
    try:
        year = int(m.group("Y"))
        month = int(m.group("M") or 1)
        day = int(m.group("D") or 1)
        hour = int(m.group("h") or 0)
        minute = int(m.group("m") or 0)
        second = int(m.group("s") or 0)
        return datetime(year, month, day, hour, minute, second)
    except (ValueError, TypeError):
        return None


# --- Main detector ---------------------------------------------------------

def detect(pdf_path: Path) -> list[Flag]:
    """Analyze PDF metadata and return a list of forgery-signal flags."""
    flags: list[Flag] = []

    if fitz is None:
        logger.warning("pymupdf not available; detect_metadata skipped")
        return flags

    try:
        doc = fitz.open(str(pdf_path))
    except Exception as exc:
        logger.warning("detect_metadata: cannot open %s: %s", pdf_path, exc)
        return flags

    try:
        meta = dict(doc.metadata or {})
    except Exception as exc:
        logger.warning("detect_metadata: cannot read metadata: %s", exc)
        try:
            doc.close()
        except Exception:
            pass
        return flags
    finally:
        try:
            doc.close()
        except Exception:
            pass

    producer_raw = meta.get("producer") or ""
    creator_raw = meta.get("creator") or ""
    author_raw = meta.get("author") or ""
    title_raw = meta.get("title") or ""
    subject_raw = meta.get("subject") or ""
    keywords_raw = meta.get("keywords") or ""
    creation_raw = meta.get("creationDate") or meta.get("creation_date") or ""
    mod_raw = meta.get("modDate") or meta.get("mod_date") or ""
    fmt_raw = meta.get("format") or ""

    producer_n = _norm(producer_raw)
    creator_n = _norm(creator_raw)

    base_evidence: dict[str, Any] = {
        "producer": producer_raw,
        "creator": creator_raw,
        "author": author_raw,
        "title": title_raw,
        "subject": subject_raw,
        "keywords": keywords_raw,
        "creation_date": creation_raw,
        "mod_date": mod_raw,
        "format": fmt_raw,
    }

    # --- (e) Missing / empty producer ------------------------------------
    if not producer_n:
        flags.append(Flag(
            id="missing_producer",
            severity="medium",
            detector=DETECTOR_NAME,
            message=(
                "Tài liệu không có trường Producer. Tài liệu ngân hàng "
                "hợp lệ luôn ghi rõ phần mềm phát hành."
            ),
            evidence=dict(base_evidence),
        ))

    editor_hit = _matches_any(producer_n, KNOWN_EDITOR_PRODUCERS)
    editor_hit_creator = _matches_any(creator_n, KNOWN_EDITOR_PRODUCERS)
    bank_hit = _matches_any(producer_n, KNOWN_BANK_PRODUCERS)

    # --- (a) Producer drift ---------------------------------------------
    # Both fields present and resolve to different tool families.
    if producer_n and creator_n:
        pf = _producer_family(producer_n)
        cf = _producer_family(creator_n)
        if pf and cf and pf != cf:
            evidence = dict(base_evidence)
            evidence["producer_family"] = pf
            evidence["creator_family"] = cf
            # Higher severity when the *producer* side is a known editor:
            # the file was last touched by an editing tool different from
            # whatever originally created it.
            severity: Severity = "high" if editor_hit else "medium"
            flags.append(Flag(
                id="producer_drift",
                severity=severity,
                detector=DETECTOR_NAME,
                message=(
                    f"Creator ('{creator_raw}') khác Producer "
                    f"('{producer_raw}'): tài liệu có thể đã được lưu lại "
                    "bằng phần mềm khác sau khi tạo."
                ),
                evidence=evidence,
            ))

    # --- (b) Editor tool detected on a bank-style document --------------
    # Producer is a known editor AND either there's no Creator field,
    # or Creator itself is also an editor / generic word processor.
    if editor_hit and not bank_hit:
        no_creator = not creator_n
        creator_is_editor = bool(editor_hit_creator)
        if no_creator or creator_is_editor:
            evidence = dict(base_evidence)
            evidence["matched_editor"] = editor_hit
            if creator_is_editor:
                evidence["matched_editor_creator"] = editor_hit_creator
            flags.append(Flag(
                id="editor_tool_detected",
                severity="high",
                detector=DETECTOR_NAME,
                message=(
                    f"Producer '{producer_raw}' là phần mềm chỉnh sửa PDF "
                    "phổ biến — bất thường đối với tài liệu ngân hàng."
                ),
                evidence=evidence,
            ))

    # --- (c) Modification after creation --------------------------------
    creation_dt = _parse_pdf_date(creation_raw)
    mod_dt = _parse_pdf_date(mod_raw)
    if creation_dt and mod_dt:
        delta = mod_dt - creation_dt
        if delta > timedelta(minutes=1):
            # Coarse severity: > 1 day is more suspicious than minutes.
            severity = "medium" if delta < timedelta(days=1) else "high"
            evidence = dict(base_evidence)
            evidence["delta_seconds"] = int(delta.total_seconds())
            flags.append(Flag(
                id="mod_after_creation",
                severity=severity,
                detector=DETECTOR_NAME,
                message=(
                    "Ngày sửa đổi (ModDate) sau ngày tạo (CreationDate) "
                    f"khoảng {int(delta.total_seconds() // 60)} phút — "
                    "có dấu hiệu chỉnh sửa sau khi phát hành."
                ),
                evidence=evidence,
            ))
    elif mod_dt and not creation_dt:
        # (d) ModDate exists but CreationDate missing — weak signal, let
        # the combiner cross-reference with other detectors.
        evidence = dict(base_evidence)
        flags.append(Flag(
            id="mod_without_creation",
            severity="low",
            detector=DETECTOR_NAME,
            message=(
                "Có ModDate nhưng thiếu CreationDate — cần đối chiếu "
                "với các tín hiệu khác."
            ),
            evidence=evidence,
        ))

    return flags
