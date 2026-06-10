"""Detector 8 — Suspicious PDF objects.

Walks the xref table and flags objects that are unusual for legitimate
Vietnamese banking documents (UNC / sao kê / hoá đơn). Inspired by peepdf's
malware-flavored object scan but re-targeted for *forgery* signals: JavaScript
actions, embedded files, fillable AcroForm flags surviving after fill-in,
external annotation launches, multiple xref streams, and dangling
"Original*" remnants left by Acrobat editing sessions.

Pure Python — uses pymupdf only; no native binaries.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Literal, TypedDict

import fitz  # pymupdf

logger = logging.getLogger(__name__)

Severity = Literal["low", "medium", "high"]


class Flag(TypedDict):
    id: str
    severity: Severity
    detector: str
    message: str
    evidence: dict[str, Any]


DETECTOR_NAME = "detect_object_anomalies"

# Bound runtime per spec — at most this many xref entries are decoded.
MAX_OBJECTS_INSPECTED = 500

# Regexes operate on the textual representation returned by
# ``fitz.Document.xref_object(i)``. That string is a pretty-printed dump of the
# object's dictionary (or a short stub for streams), so substring/regex scans
# are reliable enough for forensics signalling.
RE_JS = re.compile(r"/(JS|JavaScript)\b")
RE_EMBEDDED_FILE = re.compile(r"/(EmbeddedFile|EmbeddedFiles|Filespec)\b")
RE_ACROFORM = re.compile(r"/AcroForm\b")
RE_FIELDS = re.compile(r"/Fields\b")
RE_NEEDAPPEARANCES_TRUE = re.compile(r"/NeedAppearances\s+true\b", re.IGNORECASE)
RE_SIGFLAGS = re.compile(r"/SigFlags\s+(\d+)")
RE_LAUNCH = re.compile(r"/Launch\b")
RE_URI = re.compile(r"/URI\s*\(([^)]*)\)")
RE_GOTOR = re.compile(r"/GoToR\b")
RE_XREF_STREAM = re.compile(r"/Type\s*/XRef\b")
RE_ORIGINAL_REMNANT = re.compile(r"/(Original[A-Za-z]+|Backup|Old[A-Za-z]+)\b")
RE_PAGE_TYPE = re.compile(r"/Type\s*/Page\b")

# Executable / dangerous extensions we want to flag when seen in URIs or
# embedded file names. Bank docs should never link to or carry these.
EXECUTABLE_EXTS = (
    ".exe", ".bat", ".cmd", ".com", ".scr", ".pif", ".vbs", ".vbe",
    ".js", ".jse", ".ps1", ".psm1", ".jar", ".msi", ".lnk", ".hta",
    ".dll", ".sh", ".app", ".apk",
)


def _safe_xref_object(doc: fitz.Document, i: int) -> str:
    """Return the textual dump of object i, or '' if pymupdf refuses."""
    try:
        return doc.xref_object(i, compressed=False) or ""
    except Exception:  # pragma: no cover - defensive
        try:
            return doc.xref_object(i) or ""
        except Exception:
            return ""


def _uri_points_to_executable(uri: str) -> bool:
    low = uri.strip().lower()
    # Strip query / fragment before extension check.
    path_part = low.split("?", 1)[0].split("#", 1)[0]
    return path_part.endswith(EXECUTABLE_EXTS)


def detect(pdf_path: Path) -> list[Flag]:
    """Scan a PDF's object table for forgery-suggestive anomalies.

    Never raises — every failure is swallowed and logged, returning whatever
    flags were collected so far (or an empty list).
    """
    flags: list[Flag] = []

    try:
        doc = fitz.open(str(pdf_path))
    except Exception as exc:
        logger.warning("detect_object_anomalies: cannot open %s: %s", pdf_path, exc)
        return flags

    try:
        try:
            xref_len = doc.xref_length()
        except Exception as exc:
            logger.warning("detect_object_anomalies: xref_length failed: %s", exc)
            return flags

        # xref index 0 is the free-list head, skip it.
        last = min(xref_len, MAX_OBJECTS_INSPECTED + 1)

        js_objects: list[int] = []
        embedded_objects: list[dict[str, Any]] = []
        launch_objects: list[int] = []
        exec_uri_hits: list[dict[str, Any]] = []
        xref_stream_objects: list[int] = []
        original_remnant_hits: list[dict[str, Any]] = []
        acroform_objects: list[int] = []
        fillin_acroform: list[dict[str, Any]] = []
        page_count_seen = 0

        for i in range(1, last):
            body = _safe_xref_object(doc, i)
            if not body:
                continue

            if RE_PAGE_TYPE.search(body):
                page_count_seen += 1

            if RE_JS.search(body):
                js_objects.append(i)

            m_embed = RE_EMBEDDED_FILE.search(body)
            if m_embed:
                # Try to capture an /F (filename) hint for evidence.
                fname_match = re.search(r"/F\s*\(([^)]*)\)", body)
                fname = fname_match.group(1) if fname_match else ""
                embedded_objects.append({"xref": i, "name": fname, "kind": m_embed.group(1)})

            if RE_LAUNCH.search(body):
                launch_objects.append(i)

            for uri_match in RE_URI.finditer(body):
                uri = uri_match.group(1)
                if _uri_points_to_executable(uri):
                    exec_uri_hits.append({"xref": i, "uri": uri})

            if RE_XREF_STREAM.search(body):
                xref_stream_objects.append(i)

            m_orig = RE_ORIGINAL_REMNANT.search(body)
            if m_orig:
                original_remnant_hits.append({"xref": i, "key": m_orig.group(1)})

            if RE_ACROFORM.search(body):
                acroform_objects.append(i)
                # SigFlags bit 1 = SignaturesExist, bit 2 = AppendOnly.
                # NeedAppearances=true on a *filled* form is suspicious because
                # it tells viewers to regenerate appearances at open time —
                # often a tell that field values were changed after signing.
                sig_m = RE_SIGFLAGS.search(body)
                sig_flags = int(sig_m.group(1)) if sig_m else 0
                if RE_NEEDAPPEARANCES_TRUE.search(body) and RE_FIELDS.search(body):
                    fillin_acroform.append({"xref": i, "sig_flags": sig_flags})

        # --- a) JavaScript actions ------------------------------------------------
        if js_objects:
            flags.append(Flag(
                id="javascript_present",
                severity="high",
                detector=DETECTOR_NAME,
                message=(
                    "Tài liệu chứa hành động JavaScript (/JS hoặc /JavaScript). "
                    "Chứng từ ngân hàng hợp lệ (UNC, sao kê, hoá đơn) không bao "
                    "giờ nhúng JavaScript — dấu hiệu mạnh của tài liệu giả mạo "
                    "hoặc bị chèn mã."
                ),
                evidence={
                    "xref_ids": js_objects[:20],
                    "count": len(js_objects),
                },
            ))

        # --- b) AcroForm with FillIn / NeedAppearances after fill-in -------------
        if fillin_acroform:
            flags.append(Flag(
                id="acroform_fillin_after_fill",
                severity="medium",
                detector=DETECTOR_NAME,
                message=(
                    "AcroForm vẫn ở trạng thái cho phép chỉnh sửa "
                    "(/NeedAppearances true) dù đã có dữ liệu trong các "
                    "trường. Với mẫu UNC điền tay điều này có thể hợp lệ, "
                    "nhưng đáng nghi nếu chứng từ được coi là đã hoàn tất."
                ),
                evidence={"objects": fillin_acroform[:10]},
            ))

        # --- c) Embedded files ----------------------------------------------------
        if embedded_objects:
            severity: Severity = "medium"
            # Bump to high if any embedded filename looks executable.
            for ef in embedded_objects:
                if ef.get("name") and _uri_points_to_executable(ef["name"]):
                    severity = "high"
                    break
            flags.append(Flag(
                id="embedded_files_present",
                severity=severity,
                detector=DETECTOR_NAME,
                message=(
                    "Phát hiện tệp đính kèm bên trong PDF (/EmbeddedFile). "
                    "Bất thường đối với chứng từ ngân hàng — cần kiểm tra "
                    "nguồn gốc và nội dung tệp đính kèm."
                ),
                evidence={
                    "objects": embedded_objects[:10],
                    "count": len(embedded_objects),
                },
            ))

        # --- d) External Launch actions / executable URIs -------------------------
        if launch_objects:
            flags.append(Flag(
                id="launch_action_present",
                severity="high",
                detector=DETECTOR_NAME,
                message=(
                    "Phát hiện hành động /Launch trong PDF — có thể mở "
                    "chương trình bên ngoài khi xem tài liệu. Không hợp lệ "
                    "với chứng từ ngân hàng."
                ),
                evidence={"xref_ids": launch_objects[:20]},
            ))

        if exec_uri_hits:
            flags.append(Flag(
                id="executable_uri_link",
                severity="high",
                detector=DETECTOR_NAME,
                message=(
                    "Có liên kết URI trỏ tới tệp thực thi (.exe, .js, .vbs, "
                    ".lnk, ...). Dấu hiệu nghiêm trọng — chứng từ ngân hàng "
                    "không bao giờ chứa liên kết loại này."
                ),
                evidence={"hits": exec_uri_hits[:10]},
            ))

        # --- e) Multiple xref streams --------------------------------------------
        if len(xref_stream_objects) > 1:
            flags.append(Flag(
                id="multiple_xref_streams",
                severity="medium",
                detector=DETECTOR_NAME,
                message=(
                    f"Tài liệu chứa {len(xref_stream_objects)} xref stream "
                    "(thông thường chỉ có 1). Gợi ý PDF đã được chỉnh sửa "
                    "và lưu lại nhiều lần (incremental update)."
                ),
                evidence={
                    "xref_ids": xref_stream_objects,
                    "count": len(xref_stream_objects),
                },
            ))

        # --- f) Unusual object-count vs document size ----------------------------
        try:
            doc_page_count = doc.page_count
        except Exception:
            doc_page_count = page_count_seen or 0

        # Heuristics: legitimate PDFs typically have well above ~5 objects per
        # page (page dict + content stream + resources + fonts + images...).
        # Below ~3 obj/page on a multi-page doc is suspicious (over-stripped),
        # above ~400 obj/page is suspicious (object spam / hidden layers).
        if doc_page_count >= 2 and xref_len > 0:
            obj_per_page = (xref_len - 1) / doc_page_count
            if obj_per_page < 3:
                flags.append(Flag(
                    id="too_few_objects_for_pages",
                    severity="low",
                    detector=DETECTOR_NAME,
                    message=(
                        f"Số object ({xref_len - 1}) quá thấp so với số "
                        f"trang ({doc_page_count}). Có thể tài liệu đã bị "
                        "tước bỏ cấu trúc hoặc dựng lại từ ảnh."
                    ),
                    evidence={
                        "xref_length": xref_len,
                        "page_count": doc_page_count,
                        "objects_per_page": round(obj_per_page, 2),
                    },
                ))
            elif obj_per_page > 400:
                flags.append(Flag(
                    id="too_many_objects_for_pages",
                    severity="low",
                    detector=DETECTOR_NAME,
                    message=(
                        f"Số object ({xref_len - 1}) cao bất thường so với "
                        f"số trang ({doc_page_count}). Có thể có lớp nội "
                        "dung ẩn hoặc dữ liệu thừa từ quá trình chỉnh sửa."
                    ),
                    evidence={
                        "xref_length": xref_len,
                        "page_count": doc_page_count,
                        "objects_per_page": round(obj_per_page, 2),
                    },
                ))

        # --- Cross-reference: Acrobat edit remnants ------------------------------
        if original_remnant_hits:
            flags.append(Flag(
                id="acrobat_edit_remnants",
                severity="medium",
                detector=DETECTOR_NAME,
                message=(
                    "Phát hiện khoá object dạng /Original*, /Backup hoặc "
                    "/Old* — dấu vết còn lại từ phiên chỉnh sửa bằng "
                    "Acrobat (Edit Text & Images). Gợi ý nội dung đã bị "
                    "sửa đổi sau khi tạo lập."
                ),
                evidence={"hits": original_remnant_hits[:10]},
            ))

    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("detect_object_anomalies: unexpected failure: %s", exc)
    finally:
        try:
            doc.close()
        except Exception:
            pass

    return flags
