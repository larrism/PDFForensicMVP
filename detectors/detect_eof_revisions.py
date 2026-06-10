"""
Detector: EOF Revisions / Incremental Updates

Replicates the core signal of `pdfresurrect` in pure Python (no native binary).

Technique
---------
PDF files end with the byte marker `%%EOF`. When a PDF is edited and saved
incrementally (rather than fully rewritten), the editor APPENDS a new body,
xref, and trailer section to the end of the file followed by another `%%EOF`.
Each trailer in an incremental update contains a `/Prev` entry pointing to
the byte offset of the previous xref table — forming a chain of revisions.

Therefore:
- `%%EOF` count > 1 strongly indicates the file has multiple saved revisions.
- Presence of `/Prev` in any trailer dictionary confirms an incremental
  update chain (not just a coincidental marker inside a stream).

Caveats handled
---------------
- `%%EOF` may appear inside compressed/binary streams: we require it to be
  preceded by whitespace (\\r, \\n, or start-of-file) to reduce false hits.
- Linearized ("Fast Web View") PDFs legitimately contain TWO `%%EOF` markers
  as part of their hint-stream layout. We only flag linearized PDFs when
  there are MORE than 2 EOFs OR when a `/Prev` reference is present.
- Trailing whitespace / `%PDF` comments after the final EOF are ignored.
- Malformed PDFs: any exception during parsing returns an empty list so the
  pipeline never breaks.

Output
------
On detection, a single high-severity Flag describing the incremental update,
with byte offsets, /Prev pointers, and the linearization status as evidence.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Literal, TypedDict

logger = logging.getLogger(__name__)

Severity = Literal["low", "medium", "high"]


class Flag(TypedDict):
    id: str
    severity: Severity
    detector: str
    message: str
    evidence: dict[str, Any]


# %%EOF must be preceded by whitespace OR start of file to avoid matching
# the literal bytes inside a compressed/object stream.
_EOF_RE = re.compile(rb"(?:^|[\r\n\s])%%EOF")

# /Prev <int>  — trailer pointer to the previous xref table.
# Allow flexible whitespace between /Prev and the number.
_PREV_RE = re.compile(rb"/Prev\s+(\d+)")

# Linearization dictionary marker: a top-level dict containing /Linearized.
_LINEARIZED_RE = re.compile(rb"/Linearized\s")


def _find_eof_offsets(data: bytes) -> list[int]:
    """Return byte offsets where `%%EOF` markers occur (after whitespace)."""
    offsets: list[int] = []
    for m in _EOF_RE.finditer(data):
        # m.start() may point at the leading whitespace; locate the literal
        # `%%EOF` within the match span.
        idx = data.find(b"%%EOF", m.start(), m.end())
        if idx != -1:
            offsets.append(idx)
    return offsets


def _find_prev_references(data: bytes) -> list[int]:
    """Return all `/Prev N` integer targets found in the file."""
    refs: list[int] = []
    for m in _PREV_RE.finditer(data):
        try:
            refs.append(int(m.group(1)))
        except (ValueError, IndexError):
            continue
    return refs


def _is_linearized(data: bytes) -> bool:
    """Detect if the PDF is linearized (Fast Web View).

    Linearized PDFs place a `/Linearized` dictionary near the start of the
    file (within the first ~1024 bytes after the header), so we only scan
    the head to avoid matching the token inside an unrelated stream.
    """
    head = data[:4096]
    return bool(_LINEARIZED_RE.search(head))


def detect(pdf_path: Path) -> list[Flag]:
    """Detect incremental updates / multiple revisions in a PDF.

    Returns a list with a single high-severity Flag when more than one
    revision is present, otherwise an empty list. Never raises.
    """
    try:
        path = Path(pdf_path)
        if not path.is_file():
            logger.warning("detect_eof_revisions: file not found: %s", pdf_path)
            return []

        try:
            data = path.read_bytes()
        except OSError as exc:
            logger.warning("detect_eof_revisions: cannot read %s: %s", pdf_path, exc)
            return []

        if not data or b"%%EOF" not in data:
            # No EOF marker at all → either not a PDF or truncated; no signal.
            return []

        eof_offsets = _find_eof_offsets(data)
        prev_refs = _find_prev_references(data)
        linearized = _is_linearized(data)

        n_revisions = len(eof_offsets)

        # Decide whether to flag.
        # - n <= 1: no incremental update
        # - n == 2 AND linearized AND no /Prev: legitimate linearized layout
        # - otherwise: flag
        if n_revisions <= 1:
            return []

        if n_revisions == 2 and linearized and not prev_refs:
            return []

        # An incremental update chain is the strongest signal. A PDF that
        # was merely re-saved by some tools may show extra EOFs without
        # /Prev; we still surface it but the /Prev list confirms intent.
        message = (
            f"PDF có {n_revisions} bản chỉnh sửa (incremental updates). "
            f"Đây là dấu hiệu mạnh cho thấy file đã bị edit sau khi tạo."
        )

        flag: Flag = {
            "id": "incremental_update_detected",
            "severity": "high",
            "detector": "detect_eof_revisions",
            "message": message,
            "evidence": {
                "eof_count": n_revisions,
                "eof_offsets": eof_offsets,
                "prev_references": prev_refs,
                "is_linearized": linearized,
            },
        }
        return [flag]

    except Exception as exc:  # noqa: BLE001 — detector must never raise
        logger.exception("detect_eof_revisions failed on %s: %s", pdf_path, exc)
        return []
