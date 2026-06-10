"""Extension Batch 3 — 8 FORGED Vietnamese PDFs (incremental + metadata techniques).

Each generator builds a small genuine source PDF internally (or reuses a temp file),
then applies a forensic-detectable forgery technique:

    1. forged_incremental_amount_swap.pdf      — incremental save + amount edit
    2. forged_incremental_recipient_change.pdf — incremental save + recipient edit
    3. forged_3_revisions.pdf                  — 3 incremental saves (long xref chain)
    4. forged_foxit_editor_metadata.pdf        — Producer = "Foxit PhantomPDF Editor 11.2"
    5. forged_acrobat_pro_metadata.pdf         — Producer = "Adobe Acrobat Pro DC 23.6.20"
    6. forged_empty_producer.pdf               — Producer = "" (missing metadata)
    7. forged_producer_drift.pdf               — Creator family != Producer family
    8. forged_mod_after_creation_30days.pdf    — ModDate = CreationDate + 30 days

All labels: "high_risk".
"""
from __future__ import annotations

import logging
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import fitz  # PyMuPDF

from tests.gen_demo_pdfs import _pdf_date, _set_metadata, _draw_line, _vn

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Internal helpers — build a small genuine source PDF on the fly so each
# forged generator is self-contained (no cross-file dependency).
# ---------------------------------------------------------------------------
def _build_genuine_unc_tcb(path: Path, creation: datetime | None = None) -> None:
    """Build a Techcombank-style UNC (uỷ nhiệm chi) at `path`. Saved as a clean,
    single-revision PDF with a legit-bank producer string."""
    creation = creation or datetime(2026, 5, 14, 9, 30, 0)
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    _vn(page, 50, 60, "NGÂN HÀNG TMCP KỸ THƯƠNG VIỆT NAM (TECHCOMBANK)", size=10, bold=True)
    _vn(page, 50, 75, "Chi nhánh: Hồ Chí Minh — PGD Cộng Hòa", size=9)
    _vn(page, 50, 88, "Địa chỉ: 88 Đường Cộng Hòa, P.13, Q. Tân Bình, TP. HCM", size=9)

    _vn(page, 175, 135, "UỶ NHIỆM CHI / PAYMENT ORDER", size=15, bold=True)
    _vn(page, 240, 155, "Số: UNC202605140017", size=10)
    _vn(page, 232, 170, "Ngày / Date: 14/05/2026", size=10)

    _draw_line(page, 195)
    _vn(page, 50, 215, "NGƯỜI CHUYỂN / SENDER", size=11, bold=True)
    _vn(page, 50, 235, "Tên / Name: CÔNG TY TNHH THỰC PHẨM HỮU CƠ VIỆT NAM", size=10)
    _vn(page, 50, 250, "Số tài khoản / Account No: 19036574829011", size=10)
    _vn(page, 50, 265, "Tại ngân hàng: Techcombank — CN Hồ Chí Minh", size=10)

    _draw_line(page, 285)
    _vn(page, 50, 305, "NGƯỜI HƯỞNG / RECIPIENT", size=11, bold=True)
    _vn(page, 50, 325, "Tên / Name: CTCP VẬT TƯ NÔNG NGHIỆP MIỀN NAM", size=10)
    _vn(page, 50, 340, "Số tài khoản / Account No: 0721000384521", size=10)
    _vn(page, 50, 355, "Tại ngân hàng: Vietcombank — CN Tân Định", size=10)

    _draw_line(page, 375)
    _vn(page, 50, 395, "SỐ TIỀN / AMOUNT", size=11, bold=True)
    _vn(page, 50, 415, "Bằng số / In figures: 45,000,000 VND", size=11)
    _vn(page, 50, 432, "Bằng chữ / In words: Bốn mươi lăm triệu đồng chẵn.", size=10)

    _vn(page, 50, 465, "Nội dung / Description: Thanh toán hợp đồng cung cấp phân bón HD-2026-118", size=10)

    _vn(page, 80, 700, "Người lập", size=10)
    _vn(page, 280, 700, "Kế toán trưởng", size=10)
    _vn(page, 460, 700, "Chủ tài khoản", size=10)
    _vn(page, 90, 750, "(Ký, họ tên)", size=9)
    _vn(page, 290, 750, "(Ký, họ tên)", size=9)
    _vn(page, 465, 750, "(Ký, đóng dấu)", size=9)

    _set_metadata(
        doc,
        title="UNC202605140017",
        author="Techcombank Internet Banking",
        producer="Techcombank Internet Banking",
        creator="Techcombank Internet Banking",
        creation=creation,
    )
    doc.save(path, deflate=True)
    doc.close()


def _build_genuine_invoice_food(path: Path, creation: datetime | None = None) -> None:
    """Build a small Vietnamese VAT invoice (hoá đơn GTGT) at `path`."""
    creation = creation or datetime(2026, 4, 22, 10, 15, 0)
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    _vn(page, 50, 60, "CTCP THỰC PHẨM HỮU CƠ VIỆT NAM", size=14, bold=True)
    _vn(page, 50, 78, "Địa chỉ: 88 Đường Cộng Hòa, P.13, Q. Tân Bình, TP. HCM", size=9)
    _vn(page, 50, 92, "MST: 0312998877", size=9)

    _vn(page, 195, 135, "HOÁ ĐƠN GIÁ TRỊ GIA TĂNG", size=15, bold=True)
    _vn(page, 245, 155, "(VAT INVOICE)", size=9)

    _vn(page, 50, 190, "Số hoá đơn / Invoice No: 00077812", size=10)
    _vn(page, 50, 205, "Ngày / Date: 22/04/2026", size=10)
    _vn(page, 50, 220, "Ký hiệu / Series: AB/26E", size=10)

    _vn(page, 50, 255, "Khách hàng / Customer: Hệ thống Siêu thị Coopmart", size=10)
    _vn(page, 50, 270, "Địa chỉ: 199 Nguyễn Thái Học, Q.1, TP. HCM", size=10)
    _vn(page, 50, 285, "MST: 0301456789", size=10)

    _draw_line(page, 310)
    _vn(page, 55, 325, "STT", size=10, bold=True)
    _vn(page, 100, 325, "Mô tả hàng hoá, dịch vụ", size=10, bold=True)
    _vn(page, 330, 325, "SL", size=10, bold=True)
    _vn(page, 380, 325, "Đơn giá", size=10, bold=True)
    _vn(page, 470, 325, "Thành tiền", size=10, bold=True)
    _draw_line(page, 335)

    rows = [
        ("1", "Gạo hữu cơ ST25 5kg", "120", "180,000", "21,600,000"),
        ("2", "Rau củ quả hữu cơ (kg)", "300", "65,000", "19,500,000"),
        ("3", "Trứng gà thả vườn (vỉ 10)", "200", "55,000", "11,000,000"),
    ]
    y = 355
    for r in rows:
        _vn(page, 55, y, r[0]); _vn(page, 100, y, r[1])
        _vn(page, 330, y, r[2]); _vn(page, 380, y, r[3]); _vn(page, 470, y, r[4])
        y += 18
    _draw_line(page, y + 2)

    _vn(page, 380, y + 25, "Cộng tiền hàng:", size=10)
    _vn(page, 470, y + 25, "52,100,000", size=10)
    _vn(page, 380, y + 42, "Thuế GTGT (10%):", size=10)
    _vn(page, 470, y + 42, "5,210,000", size=10)
    _vn(page, 380, y + 60, "Tổng cộng:", size=11, bold=True)
    _vn(page, 470, y + 60, "57,310,000", size=11, bold=True)

    _vn(page, 50, y + 100, "Bằng chữ: Năm mươi bảy triệu ba trăm mười nghìn đồng chẵn.", size=10)

    _vn(page, 80, 760, "Người mua hàng", size=10)
    _vn(page, 380, 760, "Người bán hàng", size=10)

    _set_metadata(
        doc,
        title="Hoá đơn 00077812",
        author="CTCP Thực Phẩm Hữu Cơ Việt Nam",
        producer="iText 7.2.0",
        creator="iText 7.2.0",
        creation=creation,
    )
    doc.save(path, deflate=True)
    doc.close()


def _safe(fn):
    """Decorator: log + swallow exceptions so one failure doesn't kill the batch."""
    def wrapper(path: Path) -> None:
        try:
            fn(path)
        except Exception as exc:  # pragma: no cover — generation is best-effort
            logger.exception("Generator %s failed for %s: %s", fn.__name__, path, exc)
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


# ---------------------------------------------------------------------------
# 1. forged_incremental_amount_swap
# ---------------------------------------------------------------------------
@_safe
def make_forged_incremental_amount_swap(path: Path) -> None:
    """Genuine TCB UNC → reopen → cover amount → save with incremental=True.
    Triggers detect_eof_revisions (HIGH) due to double %%EOF + appended xref."""
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "src.pdf"
        _build_genuine_unc_tcb(src, creation=datetime(2026, 5, 14, 9, 30, 0))
        # Copy source bytes to destination, then incremental-edit in place
        path.write_bytes(src.read_bytes())

    doc = fitz.open(path)
    page = doc[0]
    # Cover the original "Bằng số" amount and write inflated figure on top.
    rect_fig = fitz.Rect(180, 405, 420, 425)
    page.draw_rect(rect_fig, color=(1, 1, 1), fill=(1, 1, 1), width=0)
    _vn(page, 185, 418, "Bằng số / In figures: 245,000,000 VND", size=11)

    # Also patch the "Bằng chữ" line so the document remains internally consistent.
    rect_words = fitz.Rect(180, 425, 545, 440)
    page.draw_rect(rect_words, color=(1, 1, 1), fill=(1, 1, 1), width=0)
    _vn(page, 185, 435, "Bằng chữ / In words: Hai trăm bốn mươi lăm triệu đồng chẵn.", size=10)

    doc.saveIncr()
    doc.close()


# ---------------------------------------------------------------------------
# 2. forged_incremental_recipient_change
# ---------------------------------------------------------------------------
@_safe
def make_forged_incremental_recipient_change(path: Path) -> None:
    """Genuine TCB UNC → reopen → change recipient name + account → incremental save."""
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "src.pdf"
        _build_genuine_unc_tcb(src, creation=datetime(2026, 5, 14, 9, 30, 0))
        path.write_bytes(src.read_bytes())

    doc = fitz.open(path)
    page = doc[0]
    # Cover the recipient block (3 lines around y=325..355)
    rect_recipient = fitz.Rect(50, 318, 545, 362)
    page.draw_rect(rect_recipient, color=(1, 1, 1), fill=(1, 1, 1), width=0)
    _vn(page, 50, 328, "Tên / Name: NGUYỄN VĂN BÌNH (Cá nhân)", size=10)
    _vn(page, 50, 343, "Số tài khoản / Account No: 9904712238", size=10)
    _vn(page, 50, 358, "Tại ngân hàng: VPBank — CN Sài Gòn", size=10)

    doc.saveIncr()
    doc.close()


# ---------------------------------------------------------------------------
# 3. forged_3_revisions
# ---------------------------------------------------------------------------
@_safe
def make_forged_3_revisions(path: Path) -> None:
    """Genuine invoice → 3 separate incremental saves. Each save appends a new
    xref table + %%EOF. Triggers detect_eof_revisions AND detect_xref_structure."""
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "src.pdf"
        _build_genuine_invoice_food(src, creation=datetime(2026, 4, 22, 10, 15, 0))
        path.write_bytes(src.read_bytes())

    edits = [
        (fitz.Point(50, 510), "Ghi chú: chỉnh sửa số lượng gạo lần 1", 9),
        (fitz.Point(50, 525), "Ghi chú: cập nhật đơn giá rau củ lần 2", 9),
        (fitz.Point(50, 540), "Ghi chú: điều chỉnh tổng cộng lần 3", 9),
    ]
    for point, text, size in edits:
        d = fitz.open(path)
        pg = d[0]
        _vn(pg, point.x, point.y, text, size=size)
        d.saveIncr()
        d.close()


# ---------------------------------------------------------------------------
# 4. forged_foxit_editor_metadata
# ---------------------------------------------------------------------------
@_safe
def make_forged_foxit_editor_metadata(path: Path) -> None:
    """Fresh hoá đơn but metadata says Foxit PhantomPDF Editor — a known editor tool.
    Triggers detect_metadata editor_tool_detected (HIGH)."""
    _build_genuine_invoice_food(path, creation=datetime(2026, 4, 22, 10, 15, 0))
    # Re-open and override metadata
    doc = fitz.open(path)
    creation = datetime(2026, 4, 22, 10, 15, 0)
    _set_metadata(
        doc,
        title="Hoá đơn 00077812",
        author="CTCP Thực Phẩm Hữu Cơ Việt Nam",
        producer="Foxit PhantomPDF Editor 11.2",
        creator="Foxit PhantomPDF Editor 11.2",
        creation=creation,
    )
    doc.save(path, garbage=4, deflate=True, clean=True)
    doc.close()


# ---------------------------------------------------------------------------
# 5. forged_acrobat_pro_metadata
# ---------------------------------------------------------------------------
@_safe
def make_forged_acrobat_pro_metadata(path: Path) -> None:
    """UNC with Adobe Acrobat Pro DC producer — banks never produce UNC via Acrobat.
    Triggers detect_metadata editor_tool_detected (HIGH)."""
    _build_genuine_unc_tcb(path, creation=datetime(2026, 5, 14, 9, 30, 0))
    doc = fitz.open(path)
    creation = datetime(2026, 5, 14, 9, 30, 0)
    _set_metadata(
        doc,
        title="UNC202605140017",
        author="Techcombank Internet Banking",
        producer="Adobe Acrobat Pro DC 23.6.20",
        creator="Adobe Acrobat Pro DC",
        creation=creation,
    )
    doc.save(path, garbage=4, deflate=True, clean=True)
    doc.close()


# ---------------------------------------------------------------------------
# 6. forged_empty_producer
# ---------------------------------------------------------------------------
@_safe
def make_forged_empty_producer(path: Path) -> None:
    """UNC-style PDF with totally empty producer/creator — triggers
    detect_metadata missing_producer."""
    _build_genuine_unc_tcb(path, creation=datetime(2026, 5, 14, 9, 30, 0))
    doc = fitz.open(path)
    doc.set_metadata(
        {
            "title": "",
            "author": "",
            "subject": "",
            "keywords": "",
            "creator": "",
            "producer": "",
            "creationDate": _pdf_date(datetime(2026, 5, 14, 9, 30, 0)),
            "modDate": _pdf_date(datetime(2026, 5, 14, 9, 30, 0)),
        }
    )
    doc.save(path, garbage=4, deflate=True, clean=True)
    doc.close()


# ---------------------------------------------------------------------------
# 7. forged_producer_drift
# ---------------------------------------------------------------------------
@_safe
def make_forged_producer_drift(path: Path) -> None:
    """Producer = iText 7.2.0 (library) but Creator = Foxit Editor 11 (editor).
    Triggers the Creator-vs-Producer family mismatch flag."""
    _build_genuine_invoice_food(path, creation=datetime(2026, 4, 22, 10, 15, 0))
    doc = fitz.open(path)
    creation = datetime(2026, 4, 22, 10, 15, 0)
    _set_metadata(
        doc,
        title="Hoá đơn 00077812",
        author="CTCP Thực Phẩm Hữu Cơ Việt Nam",
        producer="iText 7.2.0",
        creator="Foxit Editor 11",
        creation=creation,
    )
    doc.save(path, garbage=4, deflate=True, clean=True)
    doc.close()


# ---------------------------------------------------------------------------
# 8. forged_mod_after_creation_30days
# ---------------------------------------------------------------------------
@_safe
def make_forged_mod_after_creation_30days(path: Path) -> None:
    """ModDate is 30 days after CreationDate while producer is otherwise legit.
    Triggers mod_after_creation (suspicious post-hoc modification)."""
    # Build to a temp path, then re-open + re-save to dest so fitz doesn't
    # complain about "save to original must be incremental".
    tmp = path.with_suffix(".tmp.pdf")
    _build_genuine_invoice_food(tmp, creation=datetime(2026, 4, 22, 10, 15, 0))
    doc = fitz.open(tmp)
    creation = datetime(2026, 4, 22, 10, 15, 0)
    mod = creation + timedelta(days=30)
    _set_metadata(
        doc,
        title="Hoá đơn 00077812",
        author="CTCP Thực Phẩm Hữu Cơ Việt Nam",
        producer="iText 7.2.0",
        creator="iText 7.2.0",
        creation=creation,
        mod=mod,
    )
    doc.save(path, garbage=4, deflate=True, clean=True, incremental=False)
    doc.close()
    try: tmp.unlink()
    except: pass


# ---------------------------------------------------------------------------
# Registry — exports
# ---------------------------------------------------------------------------
LABELS_EXTRA: dict[str, str] = {
    "forged_incremental_amount_swap.pdf": "high_risk",
    "forged_incremental_recipient_change.pdf": "high_risk",
    "forged_3_revisions.pdf": "high_risk",
    "forged_foxit_editor_metadata.pdf": "high_risk",
    "forged_acrobat_pro_metadata.pdf": "high_risk",
    "forged_empty_producer.pdf": "high_risk",
    "forged_producer_drift.pdf": "high_risk",
    "forged_mod_after_creation_30days.pdf": "high_risk",
}

ALL_GENERATORS: list[tuple[str, callable]] = [
    ("forged_incremental_amount_swap.pdf", make_forged_incremental_amount_swap),
    ("forged_incremental_recipient_change.pdf", make_forged_incremental_recipient_change),
    ("forged_3_revisions.pdf", make_forged_3_revisions),
    ("forged_foxit_editor_metadata.pdf", make_forged_foxit_editor_metadata),
    ("forged_acrobat_pro_metadata.pdf", make_forged_acrobat_pro_metadata),
    ("forged_empty_producer.pdf", make_forged_empty_producer),
    ("forged_producer_drift.pdf", make_forged_producer_drift),
    ("forged_mod_after_creation_30days.pdf", make_forged_mod_after_creation_30days),
]


def register(out_dir: Path) -> dict[str, str]:
    """Run all generators against `out_dir`. Returns the labels dict so a parent
    driver can merge it into its own LABELS map."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, gen in ALL_GENERATORS:
        try:
            gen(out_dir / filename)
        except Exception as exc:  # pragma: no cover
            logger.exception("register: %s failed: %s", filename, exc)
    return dict(LABELS_EXTRA)
