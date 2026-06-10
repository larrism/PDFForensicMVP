"""Detector 9 — Producer / Creator / Date history cross-checks.

Cross-checks tool-fingerprint signals across the /Info dictionary and the XMP
metadata stream looking for inconsistencies that betray editing:

  a) xmp_history_modifications_detected
       xmpMM:History array has > 1 entry → SUSPICIOUS (real PDFs from a clean
       export rarely carry a multi-entry edit history).
  b) mod_date_old
       ModDate older than CreationDate → HIGH (broken backdating attempt).
  c) xmp_create_date_mismatch_info_create_date
       xmp:CreateDate ≠ /Info CreationDate → SUSPICIOUS (one was forgotten
       while editing).
  d) producer_in_metadata_but_not_info
       /Info Producer generic / absent but XMP Producer reveals a different
       (editor-class) tool.

Pure Python — pymupdf for the /Info dict + raw bytes scan for the XMP packet
(`<?xpacket ...?>`), parsed with xml.etree from the stdlib. Never throws:
any exception during analysis returns an empty flag list.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, TypedDict
from xml.etree import ElementTree as ET

import fitz  # pymupdf

logger = logging.getLogger(__name__)

Severity = Literal["low", "medium", "high"]


class Flag(TypedDict):
    id: str
    severity: Severity
    detector: str
    message: str
    evidence: dict[str, Any]


DETECTOR_NAME = "detect_producer_history"

# XMP namespaces we care about.
NS = {
    "x": "adobe:ns:meta/",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "xmp": "http://ns.adobe.com/xap/1.0/",
    "xmpMM": "http://ns.adobe.com/xap/1.0/mm/",
    "pdf": "http://ns.adobe.com/pdf/1.3/",
    "dc": "http://purl.org/dc/elements/1.1/",
    "stEvt": "http://ns.adobe.com/xap/1.0/sType/ResourceEvent#",
}

# Generic / "neutral" Producer strings frequently left in /Info while the
# real editor identifies itself only in XMP. Matched case-insensitively.
GENERIC_PRODUCERS = (
    "",
    "unknown",
    "pdf",
    "pdf library",
    "pdf producer",
    "pdfkit",
    "itext",
    "reportlab",
    "tcpdf",
    "fpdf",
    "ghostscript",
    "mozilla",
    "skia/pdf",
)

# Editor-class tools — if any of these appear in XMP but /Info Producer is
# generic/empty, that mismatch is a strong tampering signal.
EDITOR_TOOL_HINTS = (
    "acrobat",
    "adobe acrobat",
    "adobe photoshop",
    "photoshop",
    "illustrator",
    "indesign",
    "foxit phantompdf",
    "foxit pdf editor",
    "nitro",
    "pdf-xchange",
    "pdfescape",
    "smallpdf",
    "ilovepdf",
    "soda pdf",
    "wondershare",
    "pdfelement",
    "master pdf editor",
    "qoppa",
    "libreoffice",
    "openoffice",
    "microsoft word",
    "word for",
)


# ---------------------------------------------------------------------------
# Date parsing helpers
# ---------------------------------------------------------------------------

_PDF_DATE_RE = re.compile(
    r"""^D?:?                                    # optional D: prefix
        (?P<Y>\d{4})
        (?P<m>\d{2})?(?P<d>\d{2})?
        (?P<H>\d{2})?(?P<M>\d{2})?(?P<S>\d{2})?
        (?P<tz>Z|[+\-]\d{2}'?\d{0,2}'?)?
        $""",
    re.VERBOSE,
)


def _parse_pdf_date(raw: str | None) -> datetime | None:
    """Parse a PDF /Info date string (D:YYYYMMDDHHmmSS+HH'MM') → aware datetime."""
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    m = _PDF_DATE_RE.match(s)
    if not m:
        return None
    try:
        year = int(m.group("Y"))
        month = int(m.group("m") or 1)
        day = int(m.group("d") or 1)
        hour = int(m.group("H") or 0)
        minute = int(m.group("M") or 0)
        second = int(m.group("S") or 0)
        tz_raw = m.group("tz")
        if tz_raw in (None, "", "Z"):
            tz = timezone.utc
        else:
            sign = 1 if tz_raw[0] == "+" else -1
            digits = re.sub(r"[^\d]", "", tz_raw)
            tz_h = int(digits[0:2] or 0)
            tz_m = int(digits[2:4] or 0)
            from datetime import timedelta

            tz = timezone(sign * timedelta(hours=tz_h, minutes=tz_m))
        return datetime(year, month, day, hour, minute, second, tzinfo=tz)
    except (ValueError, TypeError):
        return None


def _parse_xmp_date(raw: str | None) -> datetime | None:
    """Parse an ISO-8601 XMP date string → aware datetime."""
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    # Python <3.11 fromisoformat doesn't accept trailing Z.
    candidate = s.replace("Z", "+00:00") if s.endswith("Z") else s
    try:
        dt = datetime.fromisoformat(candidate)
    except ValueError:
        # Last-ditch: try as a PDF date.
        return _parse_pdf_date(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


# ---------------------------------------------------------------------------
# XMP extraction
# ---------------------------------------------------------------------------

_XPACKET_BEGIN = re.compile(rb"<\?xpacket\s+begin=[^?]*\?>", re.DOTALL)
_XPACKET_END = re.compile(rb"<\?xpacket\s+end=[^?]*\?>", re.DOTALL)


def _extract_xmp_bytes(pdf_path: Path) -> bytes | None:
    """Pull the first XMP packet out of the raw PDF bytes."""
    try:
        data = pdf_path.read_bytes()
    except OSError:
        return None
    begin = _XPACKET_BEGIN.search(data)
    if not begin:
        return None
    end = _XPACKET_END.search(data, begin.end())
    if not end:
        return None
    # Body lives between the begin PI and the end PI.
    return data[begin.end():end.start()]


def _text(elem: ET.Element | None) -> str | None:
    if elem is None:
        return None
    txt = (elem.text or "").strip()
    return txt or None


def _find_first(root: ET.Element, path: str) -> ET.Element | None:
    try:
        return root.find(path, NS)
    except SyntaxError:
        return None


def _parse_xmp(xmp_bytes: bytes) -> dict[str, Any]:
    """Parse XMP XML → dict of the fields we care about."""
    out: dict[str, Any] = {
        "create_date": None,
        "modify_date": None,
        "metadata_date": None,
        "producer": None,
        "creator_tool": None,
        "history": [],
    }
    try:
        root = ET.fromstring(xmp_bytes)
    except ET.ParseError:
        return out

    out["create_date"] = _text(_find_first(root, ".//xmp:CreateDate"))
    out["modify_date"] = _text(_find_first(root, ".//xmp:ModifyDate"))
    out["metadata_date"] = _text(_find_first(root, ".//xmp:MetadataDate"))
    out["producer"] = _text(_find_first(root, ".//pdf:Producer"))
    out["creator_tool"] = _text(_find_first(root, ".//xmp:CreatorTool"))

    history: list[dict[str, str | None]] = []
    history_container = _find_first(root, ".//xmpMM:History")
    if history_container is not None:
        # Entries live inside an rdf:Seq → rdf:li chain.
        for li in history_container.findall(".//rdf:li", NS):
            entry: dict[str, str | None] = {
                "action": _text(_find_first(li, ".//stEvt:action"))
                or li.attrib.get(f"{{{NS['stEvt']}}}action"),
                "softwareAgent": _text(_find_first(li, ".//stEvt:softwareAgent"))
                or li.attrib.get(f"{{{NS['stEvt']}}}softwareAgent"),
                "when": _text(_find_first(li, ".//stEvt:when"))
                or li.attrib.get(f"{{{NS['stEvt']}}}when"),
                "changed": _text(_find_first(li, ".//stEvt:changed"))
                or li.attrib.get(f"{{{NS['stEvt']}}}changed"),
                "instanceID": _text(_find_first(li, ".//stEvt:instanceID"))
                or li.attrib.get(f"{{{NS['stEvt']}}}instanceID"),
            }
            # Drop entries with no useful content.
            if any(v for v in entry.values()):
                history.append(entry)
    out["history"] = history
    return out


# ---------------------------------------------------------------------------
# Classification helpers
# ---------------------------------------------------------------------------

def _is_generic_producer(value: str | None) -> bool:
    if not value:
        return True
    low = value.strip().lower()
    if not low:
        return True
    for token in GENERIC_PRODUCERS:
        if not token:
            continue
        if token in low:
            return True
    return False


def _looks_like_editor(value: str | None) -> bool:
    if not value:
        return False
    low = value.lower()
    return any(hint in low for hint in EDITOR_TOOL_HINTS)


def _normalise(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).lower()


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def detect(pdf_path: Path) -> list[Flag]:
    flags: list[Flag] = []
    try:
        info_producer: str | None = None
        info_creator: str | None = None
        info_create_raw: str | None = None
        info_mod_raw: str | None = None

        try:
            with fitz.open(str(pdf_path)) as doc:
                meta = doc.metadata or {}
                info_producer = meta.get("producer")
                info_creator = meta.get("creator")
                info_create_raw = meta.get("creationDate")
                info_mod_raw = meta.get("modDate")
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("pymupdf failed to open %s: %s", pdf_path, exc)
            return []

        info_create_dt = _parse_pdf_date(info_create_raw)
        info_mod_dt = _parse_pdf_date(info_mod_raw)

        xmp_bytes = _extract_xmp_bytes(pdf_path)
        xmp = _parse_xmp(xmp_bytes) if xmp_bytes else {
            "create_date": None,
            "modify_date": None,
            "metadata_date": None,
            "producer": None,
            "creator_tool": None,
            "history": [],
        }

        xmp_create_dt = _parse_xmp_date(xmp.get("create_date"))

        # ------------------------------------------------------------------
        # (a) xmp_history_modifications_detected
        # ------------------------------------------------------------------
        history = xmp.get("history") or []
        if len(history) > 1:
            producers = sorted({
                (e.get("softwareAgent") or "").strip()
                for e in history
                if (e.get("softwareAgent") or "").strip()
            })
            dates = [e.get("when") for e in history if e.get("when")]
            actions = [e.get("action") for e in history if e.get("action")]
            flags.append(Flag(
                id="xmp_history_modifications_detected",
                severity="medium",
                detector=DETECTOR_NAME,
                message=(
                    "XMP metadata chứa lịch sử chỉnh sửa với "
                    f"{len(history)} mục — file có dấu hiệu bị sửa nhiều lần."
                ),
                evidence={
                    "entry_count": len(history),
                    "producers": producers,
                    "dates": dates,
                    "actions": actions,
                    "history": history,
                },
            ))

        # ------------------------------------------------------------------
        # (b) mod_date_old — ModDate older than CreationDate
        # ------------------------------------------------------------------
        if info_create_dt and info_mod_dt and info_mod_dt < info_create_dt:
            delta_seconds = (info_create_dt - info_mod_dt).total_seconds()
            flags.append(Flag(
                id="mod_date_old",
                severity="high",
                detector=DETECTOR_NAME,
                message=(
                    "Ngày chỉnh sửa (ModDate) cũ hơn ngày tạo (CreationDate) — "
                    "dấu hiệu giả mạo ngày tháng."
                ),
                evidence={
                    "info_creation_date": info_create_raw,
                    "info_mod_date": info_mod_raw,
                    "info_creation_iso": info_create_dt.isoformat(),
                    "info_mod_iso": info_mod_dt.isoformat(),
                    "delta_seconds": delta_seconds,
                },
            ))

        # ------------------------------------------------------------------
        # (c) xmp_create_date_mismatch_info_create_date
        # ------------------------------------------------------------------
        if info_create_dt and xmp_create_dt:
            # Compare in UTC to ignore harmless tz formatting differences.
            info_utc = info_create_dt.astimezone(timezone.utc)
            xmp_utc = xmp_create_dt.astimezone(timezone.utc)
            # Allow a 1-second jitter — some writers round.
            if abs((info_utc - xmp_utc).total_seconds()) > 1:
                flags.append(Flag(
                    id="xmp_create_date_mismatch_info_create_date",
                    severity="medium",
                    detector=DETECTOR_NAME,
                    message=(
                        "xmp:CreateDate khác CreationDate trong /Info — "
                        "một trong hai có thể đã bị quên cập nhật khi chỉnh sửa."
                    ),
                    evidence={
                        "info_creation_date": info_create_raw,
                        "xmp_create_date": xmp.get("create_date"),
                        "info_creation_iso": info_utc.isoformat(),
                        "xmp_create_iso": xmp_utc.isoformat(),
                        "delta_seconds": abs(
                            (info_utc - xmp_utc).total_seconds()
                        ),
                    },
                ))

        # ------------------------------------------------------------------
        # (d) producer_in_metadata_but_not_info
        # ------------------------------------------------------------------
        xmp_producer = xmp.get("producer")
        xmp_creator_tool = xmp.get("creator_tool")
        info_generic = _is_generic_producer(info_producer)

        # Build the candidate "real" tool name from XMP.
        xmp_candidates = [v for v in (xmp_producer, xmp_creator_tool) if v]
        editor_in_xmp = next(
            (v for v in xmp_candidates if _looks_like_editor(v)),
            None,
        )

        # Real mismatch: XMP names a different tool than /Info.
        producer_mismatch = (
            xmp_producer is not None
            and info_producer is not None
            and _normalise(xmp_producer) != _normalise(info_producer)
        )

        if info_generic and editor_in_xmp:
            flags.append(Flag(
                id="producer_in_metadata_but_not_info",
                severity="medium",
                detector=DETECTOR_NAME,
                message=(
                    "/Info Producer trống hoặc generic nhưng XMP cho thấy "
                    f"công cụ chỉnh sửa: {editor_in_xmp!r}."
                ),
                evidence={
                    "info_producer": info_producer,
                    "info_creator": info_creator,
                    "xmp_producer": xmp_producer,
                    "xmp_creator_tool": xmp_creator_tool,
                    "editor_detected": editor_in_xmp,
                    "reason": "info_generic_but_xmp_editor",
                },
            ))
        elif producer_mismatch and _looks_like_editor(xmp_producer) and not _looks_like_editor(info_producer):
            flags.append(Flag(
                id="producer_in_metadata_but_not_info",
                severity="medium",
                detector=DETECTOR_NAME,
                message=(
                    "Producer trong XMP khác với /Info — XMP chỉ ra công cụ "
                    f"chỉnh sửa {xmp_producer!r} trong khi /Info ghi "
                    f"{info_producer!r}."
                ),
                evidence={
                    "info_producer": info_producer,
                    "info_creator": info_creator,
                    "xmp_producer": xmp_producer,
                    "xmp_creator_tool": xmp_creator_tool,
                    "editor_detected": xmp_producer,
                    "reason": "info_xmp_producer_mismatch",
                },
            ))

        return flags

    except Exception as exc:  # pragma: no cover - belt-and-braces
        logger.exception("detect_producer_history failed on %s: %s", pdf_path, exc)
        return []
