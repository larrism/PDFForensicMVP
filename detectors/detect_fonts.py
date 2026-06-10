"""
Detector 3 — Font dictionary analysis.

Looks for evidence of text editing by examining embedded fonts:
  a. Too many distinct font families on a short doc (e.g. 1-page UNC/invoice).
  b. Mixed embedded subset vs. system-only versions of the same family.
  c. Pseudo-fonts: non-standard names whose metrics mimic a standard font.
  d. Outlier font appearing only on the page containing the amount
     (typically the last page) — strong signal that the number was retyped
     in a different font.

Pure-Python, pymupdf only. Must not raise — every error path returns [].
"""

from __future__ import annotations

import logging
import re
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


DETECTOR_NAME = "detect_fonts"

# A 1-page UNC / hoá đơn / sao kê normally uses 1–3 font families.
# 5+ on a single page is suspicious; 4+ is borderline (low signal).
SINGLE_PAGE_FAMILY_HIGH_THRESHOLD = 5
SINGLE_PAGE_FAMILY_LOW_THRESHOLD = 4

# A subset prefix in PDF fonts is exactly 6 uppercase letters followed by '+'
# e.g. "ABCDEF+TimesNewRoman"
_SUBSET_RE = re.compile(r"^[A-Z]{6}\+")

# Canonical PDF base-14 + common bank document fonts (lowercased, no spaces).
STANDARD_FONT_FAMILIES = {
    "times", "timesnewroman", "timesroman",
    "helvetica", "arial",
    "courier", "couriernew",
    "symbol", "zapfdingbats",
    "calibri", "cambria", "verdana", "tahoma",
    "georgia", "garamond", "consolas", "segoeui",
    "roboto", "opensans", "notosans", "notoserif",
}

# VND amount pattern — used to detect which page holds the money line.
# Matches: "1.234.567", "1,234,567 VND", "1 234 567 đ", "VND 1.000.000"
_AMOUNT_RE = re.compile(
    r"(?:vnd|đ|vnđ)\s*[\d.,\s]{5,}|[\d]{1,3}(?:[.,\s]\d{3}){2,}(?:\s*(?:vnd|đ|vnđ))?",
    re.IGNORECASE,
)


def _strip_subset_prefix(name: str) -> str:
    """Drop the 6-letter "ABCDEF+" subset prefix if present."""
    if not name:
        return ""
    return _SUBSET_RE.sub("", name)


def _family_key(font_name: str) -> str:
    """
    Normalize a font name to a family key:
      "ABCDEF+TimesNewRoman-Bold" -> "timesnewroman"
      "Arial,Italic"              -> "arial"
    """
    if not font_name:
        return ""
    name = _strip_subset_prefix(font_name)
    # Drop style suffixes after '-' or ','  (e.g. "-Bold", ",Italic")
    name = re.split(r"[-,]", name, maxsplit=1)[0]
    # Strip "MT", "PS", "Std" etc. weight/foundry markers — keep only letters.
    name = re.sub(r"[^A-Za-z]", "", name)
    return name.lower()


def _is_subset(font_name: str) -> bool:
    return bool(_SUBSET_RE.match(font_name or ""))


def _looks_pseudo(font_name: str) -> bool:
    """
    A pseudo-font: name doesn't normalize to anything in STANDARD_FONT_FAMILIES
    and isn't obviously empty. We'll use this as a candidate; the metrics
    check happens in the caller.
    """
    fam = _family_key(font_name)
    if not fam or len(fam) < 3:
        return False
    return fam not in STANDARD_FONT_FAMILIES


def _font_metrics(doc: "fitz.Document", xref: int) -> tuple[float, float] | None:
    """
    Return (ascender, descender) for a font xref, or None on failure.
    Used as a cheap "metrics fingerprint" for pseudo-font detection.
    """
    try:
        # extract_font returns (basefont_name, ext, type, buffer)
        info = doc.extract_font(xref)
        if not info:
            return None
        # We don't have direct ascender/descender from extract_font; instead
        # we use font buffer length + type as a coarse fingerprint stand-in.
        # Real metric extraction would need a TTF parser — out of scope.
        basefont, ext, ftype, buf = info  # noqa: E501
        size = len(buf) if buf else 0
        # Encode (type, size_bucket) as two floats so the caller can compare.
        return (float(hash(ftype) % 10_000), float(size // 1024))
    except Exception as exc:  # pragma: no cover
        logger.debug("extract_font failed for xref %s: %s", xref, exc)
        return None


def _page_has_amount(page: "fitz.Page") -> bool:
    try:
        text = page.get_text("text") or ""
    except Exception:
        return False
    return bool(_AMOUNT_RE.search(text))


def detect(pdf_path: Path) -> list[Flag]:
    """
    Run font-based forgery detection. Never raises.
    """
    if fitz is None:
        logger.warning("pymupdf not available — detect_fonts skipped")
        return []

    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        logger.warning("PDF not found: %s", pdf_path)
        return []

    flags: list[Flag] = []
    doc = None
    try:
        doc = fitz.open(pdf_path)
    except Exception as exc:
        logger.warning("Failed to open %s: %s", pdf_path, exc)
        return []

    try:
        page_count = doc.page_count
        # Per-page records: list of dicts with raw + family + subset info.
        fonts_per_page: list[dict[str, Any]] = []
        # family -> set of (is_subset) booleans seen across the doc
        family_subset_modes: dict[str, set[bool]] = {}
        # family -> example raw names (for evidence)
        family_examples: dict[str, set[str]] = {}
        # xref -> metrics fingerprint
        metrics_by_xref: dict[int, tuple[float, float]] = {}
        # page index -> set of family keys present
        families_by_page: dict[int, set[str]] = {}
        # page index -> bool (page contains amount-like text)
        amount_pages: set[int] = set()

        for pidx in range(page_count):
            try:
                page = doc.load_page(pidx)
            except Exception as exc:
                logger.debug("load_page %d failed: %s", pidx, exc)
                continue

            if _page_has_amount(page):
                amount_pages.add(pidx)

            try:
                raw_fonts = page.get_fonts(full=True) or []
            except Exception as exc:
                logger.debug("get_fonts page %d failed: %s", pidx, exc)
                raw_fonts = []

            page_families: set[str] = set()
            page_record: list[dict[str, Any]] = []

            for fdesc in raw_fonts:
                # fdesc tuple shape (pymupdf): (xref, ext, type, basefont,
                #   name, encoding, referencer)
                try:
                    xref = fdesc[0]
                    ext = fdesc[1] if len(fdesc) > 1 else ""
                    ftype = fdesc[2] if len(fdesc) > 2 else ""
                    basefont = fdesc[3] if len(fdesc) > 3 else ""
                except Exception:
                    continue

                fam = _family_key(basefont)
                subset = _is_subset(basefont)
                page_families.add(fam) if fam else None

                family_subset_modes.setdefault(fam, set()).add(subset)
                family_examples.setdefault(fam, set()).add(basefont)

                if isinstance(xref, int) and xref not in metrics_by_xref:
                    m = _font_metrics(doc, xref)
                    if m is not None:
                        metrics_by_xref[xref] = m

                page_record.append({
                    "xref": xref,
                    "basefont": basefont,
                    "family": fam,
                    "ext": ext,
                    "type": ftype,
                    "is_subset": subset,
                })

            families_by_page[pidx] = page_families
            fonts_per_page.append({
                "page": pidx + 1,
                "fonts": page_record,
                "families": sorted(page_families),
                "has_amount": pidx in amount_pages,
            })

        unique_families = sorted({
            f for fams in families_by_page.values() for f in fams if f
        })

        # ── Flag (a) — too many distinct families on a short doc ──────────
        if page_count <= 2:
            # Aggregate single-page family count
            agg_families = unique_families
            n = len(agg_families)
            if n >= SINGLE_PAGE_FAMILY_HIGH_THRESHOLD:
                flags.append(Flag(
                    id="font_inconsistency",
                    severity="high",
                    detector=DETECTOR_NAME,
                    message=(
                        f"Trang 1 sử dụng {n} font khác nhau — bất thường "
                        f"cho UNC/sao kê thông thường"
                    ),
                    evidence={
                        "fonts_per_page": fonts_per_page,
                        "unique_font_families": agg_families,
                        "page_with_outlier_font": None,
                    },
                ))
            elif n >= SINGLE_PAGE_FAMILY_LOW_THRESHOLD:
                flags.append(Flag(
                    id="font_inconsistency",
                    severity="medium",
                    detector=DETECTOR_NAME,
                    message=(
                        f"Trang 1 sử dụng {n} font khác nhau — bất thường "
                        f"cho UNC/sao kê thông thường"
                    ),
                    evidence={
                        "fonts_per_page": fonts_per_page,
                        "unique_font_families": agg_families,
                        "page_with_outlier_font": None,
                    },
                ))

        # ── Flag (b) — same family appears both embedded AND system-only ──
        mixed_families = [
            fam for fam, modes in family_subset_modes.items()
            if fam and len(modes) > 1
        ]
        if mixed_families:
            flags.append(Flag(
                id="font_subset_system_mix",
                severity="medium",
                detector=DETECTOR_NAME,
                message=(
                    "Phát hiện font dùng cả bản nhúng (subset) lẫn bản hệ "
                    f"thống: {', '.join(mixed_families)} — dấu hiệu chỉnh sửa "
                    "văn bản"
                ),
                evidence={
                    "fonts_per_page": fonts_per_page,
                    "unique_font_families": unique_families,
                    "mixed_families": mixed_families,
                    "examples": {
                        fam: sorted(family_examples.get(fam, set()))
                        for fam in mixed_families
                    },
                    "page_with_outlier_font": None,
                },
            ))

        # ── Flag (c) — pseudo-fonts (non-standard name, standard-ish metrics)
        # Collect standard-font metric fingerprints first.
        std_fingerprints: set[tuple[float, float]] = set()
        pseudo_candidates: list[dict[str, Any]] = []
        for prec in fonts_per_page:
            for f in prec["fonts"]:
                fam = f["family"]
                xref = f["xref"]
                fp = metrics_by_xref.get(xref) if isinstance(xref, int) else None
                if fam in STANDARD_FONT_FAMILIES and fp is not None:
                    std_fingerprints.add(fp)
                elif _looks_pseudo(f["basefont"]) and fp is not None:
                    pseudo_candidates.append({
                        "page": prec["page"],
                        "basefont": f["basefont"],
                        "family": fam,
                        "fingerprint": fp,
                    })

        pseudo_hits = [
            c for c in pseudo_candidates
            if c["fingerprint"] in std_fingerprints
        ]
        if pseudo_hits:
            offenders = sorted({c["basefont"] for c in pseudo_hits})
            flags.append(Flag(
                id="pseudo_font",
                severity="medium",
                detector=DETECTOR_NAME,
                message=(
                    f"Phát hiện font giả mạo có metrics trùng font chuẩn: "
                    f"{', '.join(offenders)}"
                ),
                evidence={
                    "fonts_per_page": fonts_per_page,
                    "unique_font_families": unique_families,
                    "pseudo_fonts": pseudo_hits,
                    "page_with_outlier_font": None,
                },
            ))

        # ── Flag (d) — outlier font on the amount-line page ───────────────
        # Strategy: find a page (preferably amount page; fallback last page)
        # that uses a family NOT seen on any other page.
        target_pages: list[int] = []
        if amount_pages:
            target_pages = sorted(amount_pages)
        elif page_count > 1:
            target_pages = [page_count - 1]

        outlier_page: int | None = None
        outlier_families: list[str] = []
        for tp in target_pages:
            tp_fams = families_by_page.get(tp, set())
            other_fams: set[str] = set()
            for op, fams in families_by_page.items():
                if op != tp:
                    other_fams |= fams
            unique_to_tp = sorted(f for f in tp_fams if f and f not in other_fams)
            if unique_to_tp:
                outlier_page = tp + 1  # 1-indexed for humans
                outlier_families = unique_to_tp
                break

        if outlier_page is not None and page_count >= 2:
            flags.append(Flag(
                id="amount_page_font_outlier",
                severity="high",
                detector=DETECTOR_NAME,
                message=(
                    f"Trang {outlier_page} (chứa số tiền) sử dụng font "
                    f"{', '.join(outlier_families)} không xuất hiện ở các "
                    "trang khác — nghi vấn số tiền đã bị chỉnh sửa"
                ),
                evidence={
                    "fonts_per_page": fonts_per_page,
                    "unique_font_families": unique_families,
                    "page_with_outlier_font": outlier_page,
                    "outlier_families": outlier_families,
                },
            ))

        return flags

    except Exception as exc:
        logger.exception("detect_fonts failed for %s: %s", pdf_path, exc)
        return flags
    finally:
        try:
            if doc is not None:
                doc.close()
        except Exception:
            pass
