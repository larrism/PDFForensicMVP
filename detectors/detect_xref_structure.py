"""
Detector 5 — Cross-reference table structure validation.

Replicates the core signals of `qpdf --check` and `pdfresurrect` in pure
Python. We probe the PDF's xref machinery for three classes of evidence
that the file has been edited or is structurally inconsistent:

  1. Multiple xref tables chained via /Prev (incremental updates).
  2. Strict parser rejects the file but a lax parser accepts it
     (forgiving xref/trailer corruption).
  3. The /Info object reference changes across xref revisions
     (someone rewrote metadata in a later revision).

Returns a list[Flag] — never raises.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Literal, TypedDict

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Shared types (kept inline so the detector is self-contained).
# ---------------------------------------------------------------------------

Severity = Literal["low", "medium", "high"]


class Flag(TypedDict):
    id: str
    severity: Severity
    detector: str
    message: str
    evidence: dict[str, Any]


_DETECTOR_NAME = "detect_xref_structure"

# Cap how many bytes we scan for raw-byte heuristics. Large enough to cover
# typical banking PDFs (sao kê can be 200+ pages) but bounded so we stay
# inside the sub-second budget.
_RAW_BYTE_CAP = 8 * 1024 * 1024  # 8 MB

# Regexes for the byte-level fallback. Compiled once at import.
_RE_STARTXREF = re.compile(rb"startxref\s+(\d+)")
_RE_TRAILER = re.compile(rb"\btrailer\b")
_RE_XREF_KEYWORD = re.compile(rb"(?m)^\s*xref\s*$")
_RE_PREV = re.compile(rb"/Prev\s+(\d+)")
_RE_INFO_REF = re.compile(rb"/Info\s+(\d+)\s+(\d+)\s+R")
_RE_LINEARIZED = re.compile(rb"/Linearized")
_RE_EOF = re.compile(rb"%%EOF")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_flag(
    flag_id: str,
    severity: Severity,
    message: str,
    evidence: dict[str, Any],
) -> Flag:
    return Flag(
        id=flag_id,
        severity=severity,
        detector=_DETECTOR_NAME,
        message=message,
        evidence=evidence,
    )


def _read_bytes(pdf_path: Path) -> bytes:
    """Read up to _RAW_BYTE_CAP bytes from the PDF. Empty bytes on failure."""
    try:
        with pdf_path.open("rb") as fh:
            return fh.read(_RAW_BYTE_CAP)
    except OSError as exc:
        logger.warning("xref_structure: cannot read %s: %s", pdf_path, exc)
        return b""


def _byte_chain_walk(data: bytes) -> dict[str, Any]:
    """
    Walk the xref chain by following startxref → trailer → /Prev pointers
    purely from raw bytes. Returns a dict with:
      offsets:      list[int]   — every xref offset visited (in chain order)
      info_refs:    list[str]   — "obj gen" pairs of /Info per revision
      linearized:   bool
      eof_count:    int
      xref_keyword_count: int   — count of standalone 'xref' lines
      trailer_count: int
    """
    info_refs: list[str] = []
    offsets: list[int] = []

    # startxref of the LAST trailer is the entry point.
    last_startxref = None
    for match in _RE_STARTXREF.finditer(data):
        last_startxref = int(match.group(1))

    visited: set[int] = set()
    cursor = last_startxref
    # Hard cap on chain length to prevent pathological loops.
    max_hops = 64

    while cursor is not None and cursor not in visited and len(offsets) < max_hops:
        visited.add(cursor)
        offsets.append(cursor)

        if cursor < 0 or cursor >= len(data):
            break

        # The trailer dict appears AFTER the xref table at `cursor`.
        # Find the nearest 'trailer' keyword at/after cursor and parse the
        # following dict for /Prev and /Info. If the xref is an xref stream
        # (cross-ref stream, no 'trailer' keyword), fall back to scanning a
        # window after the cursor for /Prev and /Info.
        trailer_match = _RE_TRAILER.search(data, cursor)
        window_start = trailer_match.end() if trailer_match else cursor
        # Look at the next ~4KB for the trailer dict / xref stream dict.
        window = data[window_start : window_start + 4096]

        info_match = _RE_INFO_REF.search(window)
        if info_match:
            info_refs.append(f"{info_match.group(1).decode()} {info_match.group(2).decode()}")

        prev_match = _RE_PREV.search(window)
        if not prev_match:
            break
        try:
            cursor = int(prev_match.group(1))
        except ValueError:
            break

    return {
        "offsets": offsets,
        "info_refs": info_refs,
        "linearized": bool(_RE_LINEARIZED.search(data[:2048])),
        "eof_count": len(_RE_EOF.findall(data)),
        "xref_keyword_count": len(_RE_XREF_KEYWORD.findall(data)),
        "trailer_count": len(_RE_TRAILER.findall(data)),
    }


def _try_pypdf(pdf_path: Path, strict: bool) -> tuple[bool, str | None]:
    """
    Attempt to open with pypdf at the given strictness.
    Returns (success, error_message).
    """
    try:
        import pypdf  # local import so the module loads even if dep is missing
    except ImportError as exc:
        return False, f"pypdf_missing: {exc}"

    try:
        with pdf_path.open("rb") as fh:
            reader = pypdf.PdfReader(fh, strict=strict)
            # Force xref/trailer parsing by touching pages.
            _ = len(reader.pages)
        return True, None
    except Exception as exc:  # noqa: BLE001 — detector must never throw
        return False, f"{type(exc).__name__}: {exc}"


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def detect(pdf_path: Path) -> list[Flag]:
    """
    Inspect the cross-reference structure of a PDF and emit flags for any
    signals consistent with incremental editing or xref corruption.
    """
    flags: list[Flag] = []

    try:
        if not pdf_path.exists() or not pdf_path.is_file():
            logger.info("xref_structure: path does not exist: %s", pdf_path)
            return flags

        data = _read_bytes(pdf_path)
        if not data:
            return flags

        # --- Byte-level chain walk (always runs; cheap and resilient) -----
        chain = _byte_chain_walk(data)
        chain_len = len(chain["offsets"])
        info_refs: list[str] = chain["info_refs"]

        # --- pypdf strict vs lax probe -----------------------------------
        lax_ok, lax_err = _try_pypdf(pdf_path, strict=False)
        strict_ok, strict_err = _try_pypdf(pdf_path, strict=True)

        # 1. Incremental update chain (multiple xref tables).
        #    The chain walker counts revisions reached via /Prev. If we get
        #    more than one xref offset, the file has been incrementally
        #    updated at least once — a high-confidence forgery signal for
        #    documents that should be single-revision (UNC, hoá đơn).
        if chain_len > 1:
            flags.append(
                _make_flag(
                    flag_id="xref_chain_detected",
                    severity="high",
                    message=(
                        f"Phát hiện {chain_len} bảng tham chiếu chéo (xref) "
                        "liên kết qua /Prev — tài liệu đã được chỉnh sửa "
                        "tăng cường (incremental update)."
                    ),
                    evidence={
                        "xref_revisions": chain_len,
                        "xref_offsets": chain["offsets"],
                        "eof_markers": chain["eof_count"],
                        "xref_keyword_count": chain["xref_keyword_count"],
                        "trailer_count": chain["trailer_count"],
                        "linearized": chain["linearized"],
                    },
                )
            )
        elif chain_len == 0 and chain["xref_keyword_count"] >= 2:
            # Couldn't follow /Prev (e.g. xref streams) but raw byte count
            # of 'xref' / 'trailer' still suggests multiple revisions.
            flags.append(
                _make_flag(
                    flag_id="xref_chain_detected",
                    severity="high",
                    message=(
                        f"Phát hiện {chain['xref_keyword_count']} khối xref "
                        "trong byte thô — nghi vấn chỉnh sửa tăng cường."
                    ),
                    evidence={
                        "xref_keyword_count": chain["xref_keyword_count"],
                        "trailer_count": chain["trailer_count"],
                        "eof_markers": chain["eof_count"],
                        "linearized": chain["linearized"],
                        "source": "raw_byte_fallback",
                    },
                )
            )

        # 2. Strict parser fails, lax parser succeeds → xref corruption.
        if lax_ok and not strict_ok:
            flags.append(
                _make_flag(
                    flag_id="xref_corruption",
                    severity="medium",
                    message=(
                        "Bảng xref có sai lệch cấu trúc: trình phân tích "
                        "nghiêm ngặt từ chối nhưng trình phân tích linh hoạt "
                        "vẫn mở được — dấu hiệu chỉnh sửa thủ công."
                    ),
                    evidence={
                        "strict_error": strict_err,
                        "lax_ok": True,
                        "xref_revisions": chain_len,
                        "eof_markers": chain["eof_count"],
                    },
                )
            )
        elif not lax_ok and not strict_ok:
            # Both parsers failed — file is badly damaged. Still worth
            # flagging at low severity so the reviewer knows we couldn't
            # validate the xref at all.
            flags.append(
                _make_flag(
                    flag_id="xref_unparseable",
                    severity="low",
                    message=(
                        "Không thể phân tích bảng xref bằng cả hai chế độ — "
                        "tệp có thể hỏng hoặc bị cắt xén."
                    ),
                    evidence={
                        "strict_error": strict_err,
                        "lax_error": lax_err,
                        "eof_markers": chain["eof_count"],
                    },
                )
            )

        # 3. /Info reference changed across revisions → metadata edited.
        unique_info = [ref for ref in dict.fromkeys(info_refs)]
        if len(unique_info) > 1:
            flags.append(
                _make_flag(
                    flag_id="trailer_info_changed",
                    severity="medium",
                    message=(
                        "Tham chiếu /Info trong trailer thay đổi giữa các "
                        f"phiên bản xref ({' → '.join(unique_info)}) — "
                        "metadata đã bị viết lại."
                    ),
                    evidence={
                        "info_refs_in_chain_order": info_refs,
                        "distinct_info_refs": unique_info,
                        "xref_revisions": chain_len,
                    },
                )
            )

    except Exception as exc:  # noqa: BLE001 — detector contract: never throw
        logger.exception("xref_structure: unexpected failure on %s: %s", pdf_path, exc)
        return []

    return flags
