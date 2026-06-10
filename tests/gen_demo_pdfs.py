"""Generate 10 demo PDFs (5 genuine + 5 forged) for PDFForensicMVP pipeline tests.

Run:
    python tests/gen_demo_pdfs.py

Creates ./demo_pdfs/*.pdf relative to current working directory.
"""
from __future__ import annotations

import io
import os
from datetime import datetime, timedelta
from pathlib import Path

import fitz  # PyMuPDF

# ---------------------------------------------------------------------------
# Vietnamese font discovery — PyMuPDF's built-in helv/hebo can't render
# diacritics. We pick a system Unicode font once at import time and embed
# it on every text call via _vn() / _vn_bold(). Once embedded the PDF is
# portable, the source-machine font no longer matters.
# ---------------------------------------------------------------------------
_FONT_CANDIDATES_REG = [
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",         # macOS
    "/Library/Fonts/Arial Unicode.ttf",                              # macOS legacy
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",          # Debian fonts-noto-core
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",              # Debian fonts-dejavu-core
    "/Library/Fonts/Microsoft/Arial Unicode.ttf",
]
_FONT_CANDIDATES_BOLD = [
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",         # macOS — bold via fontfile inferred from same file
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

def _first_existing(paths: list[str]) -> str | None:
    for p in paths:
        if os.path.exists(p):
            return p
    return None

VN_FONT_REG = _first_existing(_FONT_CANDIDATES_REG)
VN_FONT_BOLD = _first_existing(_FONT_CANDIDATES_BOLD) or VN_FONT_REG


# ---------------------------------------------------------------------------
# Monkey-patch fitz.Document.save → auto-call subset_fonts() first.
# Without this Arial Unicode (~25MB) is embedded in full per PDF; with subset
# only the glyphs actually used are kept (~30-50KB per file).
# ---------------------------------------------------------------------------
_original_fitz_save = fitz.Document.save

def _save_with_subset(self, *args, **kwargs):
    try:
        self.subset_fonts()
    except Exception:
        pass  # noop on docs without embedded fonts or unsupported pdf flavor
    return _original_fitz_save(self, *args, **kwargs)

fitz.Document.save = _save_with_subset


def _vn(page: fitz.Page, x: float, y: float, s: str, size: int = 11, bold: bool = False) -> None:
    """Vietnamese-aware text insertion. Embeds Unicode font on first use per page."""
    fontfile = VN_FONT_BOLD if bold else VN_FONT_REG
    if fontfile:
        fontname = f"vnb_{abs(hash(fontfile)) % 10000}" if bold else f"vnr_{abs(hash(fontfile)) % 10000}"
        page.insert_text(
            fitz.Point(x, y), s,
            fontfile=fontfile, fontname=fontname,
            fontsize=size, color=(0, 0, 0),
        )
    else:
        # Fallback: no Vietnamese font available, use built-in helv (ASCII-only)
        page.insert_text(
            fitz.Point(x, y), s,
            fontname="hebo" if bold else "helv",
            fontsize=size, color=(0, 0, 0),
        )

# ---------------------------------------------------------------------------
# Expected verdicts — consumed by test_pipeline.py
# ---------------------------------------------------------------------------
LABELS: dict[str, str] = {
    "genuine_invoice_1.pdf": "clean",
    "genuine_unc_1.pdf": "clean",
    "genuine_statement_1.pdf": "clean",
    "genuine_invoice_2.pdf": "clean",
    "genuine_invoice_3.pdf": "clean",
    "forged_amount_edited.pdf": "high_risk",
    "forged_metadata_stripped.pdf": "high_risk",
    "forged_producer_swapped.pdf": "high_risk",
    "forged_backdated.pdf": "high_risk",
    "forged_multiple_revisions.pdf": "high_risk",
}

# Merge labels from extension batches at module import time so test_pipeline
# can see the full 40-PDF dataset without having to run main() first.
def _merge_extension_labels() -> None:
    for mod_name in (
        "tests.gen_demo_pdfs_unc",
        "tests.gen_demo_pdfs_other",
        "tests.gen_demo_pdfs_forged_meta",
        "tests.gen_demo_pdfs_forged_advanced",
    ):
        try:
            mod = __import__(mod_name, fromlist=["LABELS_EXTRA"])
            extra = getattr(mod, "LABELS_EXTRA", {})
            LABELS.update(extra)
        except ImportError:
            pass  # extension not present yet

OUT_DIR = Path("demo_pdfs")

# PDF date format: D:YYYYMMDDHHmmSS+07'00'
def _pdf_date(dt: datetime, tz: str = "+07'00'") -> str:
    return "D:" + dt.strftime("%Y%m%d%H%M%S") + tz


def _set_metadata(
    doc: fitz.Document,
    *,
    title: str,
    author: str,
    producer: str,
    creator: str,
    creation: datetime,
    mod: datetime | None = None,
) -> None:
    mod = mod or creation
    doc.set_metadata(
        {
            "title": title,
            "author": author,
            "subject": "",
            "keywords": "",
            "creator": creator,
            "producer": producer,
            "creationDate": _pdf_date(creation),
            "modDate": _pdf_date(mod),
        }
    )


def _draw_line(page: fitz.Page, y: float, x0: float = 50, x1: float = 545) -> None:
    page.draw_line(fitz.Point(x0, y), fitz.Point(x1, y), color=(0, 0, 0), width=0.6)


def _text(page: fitz.Page, x: float, y: float, s: str, size: int = 11, bold: bool = False) -> None:
    font = "hebo" if bold else "helv"
    page.insert_text(fitz.Point(x, y), s, fontname=font, fontsize=size, color=(0, 0, 0))


# ---------------------------------------------------------------------------
# GENUINE 1 — Hoá đơn GTGT (iText 7.2.0)
# ---------------------------------------------------------------------------
def make_genuine_invoice_1(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4

    _text(page, 50, 60, "CONG TY TNHH XYZ", size=14, bold=True)
    _text(page, 50, 78, "Dia chi: 123 Le Loi, Quan 1, TP. Ho Chi Minh", size=9)
    _text(page, 50, 92, "MST: 0312345678", size=9)

    _text(page, 200, 130, "HOA DON GIA TRI GIA TANG", size=15, bold=True)
    _text(page, 245, 150, "(VAT INVOICE)", size=9)

    _text(page, 50, 185, "So hoa don / Invoice No: 00012345", size=10)
    _text(page, 50, 200, "Ngay / Date: 15/03/2026", size=10)
    _text(page, 50, 215, "Ky hieu / Series: AA/26E", size=10)

    _text(page, 50, 250, "Khach hang / Customer: Cong ty Co phan ABC", size=10)
    _text(page, 50, 265, "Dia chi: 45 Nguyen Hue, Quan 1, TP.HCM", size=10)
    _text(page, 50, 280, "MST: 0309876543", size=10)

    _draw_line(page, 310)
    _text(page, 55, 325, "STT", size=10, bold=True)
    _text(page, 100, 325, "Mo ta hang hoa, dich vu", size=10, bold=True)
    _text(page, 330, 325, "SL", size=10, bold=True)
    _text(page, 380, 325, "Don gia", size=10, bold=True)
    _text(page, 470, 325, "Thanh tien", size=10, bold=True)
    _draw_line(page, 335)

    rows = [
        ("1", "Dich vu tu van phap ly thang 3/2026", "1", "20,000,000", "20,000,000"),
        ("2", "Phi tham dinh hop dong", "2", "5,000,000", "10,000,000"),
        ("3", "Phi cong chung tai lieu", "5", "500,000", "2,500,000"),
    ]
    y = 355
    for r in rows:
        _text(page, 55, y, r[0]); _text(page, 100, y, r[1])
        _text(page, 330, y, r[2]); _text(page, 380, y, r[3]); _text(page, 470, y, r[4])
        y += 18
    _draw_line(page, y + 2)

    _text(page, 380, y + 25, "Cong tien hang:", size=10)
    _text(page, 470, y + 25, "32,500,000", size=10)
    _text(page, 380, y + 42, "Thue GTGT (10%):", size=10)
    _text(page, 470, y + 42, "3,250,000", size=10)
    _text(page, 380, y + 60, "Tong cong:", size=11, bold=True)
    _text(page, 470, y + 60, "35,750,000", size=11, bold=True)

    _text(page, 50, y + 100, "Bang chu: Ba muoi lam trieu bay tram nam muoi nghin dong chan.", size=10)

    _text(page, 80, 760, "Nguoi mua hang", size=10)
    _text(page, 380, 760, "Nguoi ban hang", size=10)
    _text(page, 95, 800, "(Ky, ho ten)", size=9)
    _text(page, 395, 800, "(Ky, ho ten)", size=9)

    creation = datetime(2026, 3, 15, 9, 30, 0)
    _set_metadata(
        doc,
        title="Hoa don 00012345",
        author="CONG TY TNHH XYZ",
        producer="iText 7.2.0",
        creator="iText 7.2.0",
        creation=creation,
    )
    doc.save(path, deflate=True)
    doc.close()


# ---------------------------------------------------------------------------
# GENUINE 2 — UNC (VPBank Online Banking)
# ---------------------------------------------------------------------------
def make_genuine_unc_1(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    _text(page, 50, 60, "NGAN HANG TMCP VIET NAM THINH VUONG (VPBANK)", size=10, bold=True)
    _text(page, 50, 75, "Chi nhanh: Ho Chi Minh", size=9)

    _text(page, 175, 130, "UY NHIEM CHI / PAYMENT ORDER", size=15, bold=True)
    _text(page, 250, 150, "So: UNC202604120001", size=10)
    _text(page, 245, 165, "Ngay / Date: 12/04/2026", size=10)

    _draw_line(page, 195)
    _text(page, 50, 215, "NGUOI CHUYEN / SENDER", size=11, bold=True)
    _text(page, 50, 235, "Ten / Name: NGUYEN VAN A", size=10)
    _text(page, 50, 250, "So tai khoan / Account No: 0987654321", size=10)
    _text(page, 50, 265, "Tai ngan hang: VPBank - CN HCM", size=10)

    _draw_line(page, 285)
    _text(page, 50, 305, "NGUOI HUONG / RECIPIENT", size=11, bold=True)
    _text(page, 50, 325, "Ten / Name: CONG TY TNHH ABC", size=10)
    _text(page, 50, 340, "So tai khoan / Account No: 0123456789", size=10)
    _text(page, 50, 355, "Tai ngan hang: Vietcombank - CN Ha Noi", size=10)

    _draw_line(page, 375)
    _text(page, 50, 395, "SO TIEN / AMOUNT", size=11, bold=True)
    _text(page, 50, 415, "Bang so / In figures: 15,000,000 VND", size=11)
    _text(page, 50, 432, "Bang chu / In words: Muoi lam trieu dong chan.", size=10)

    _text(page, 50, 465, "Noi dung / Description: Thanh toan hop dong so HD-2026-045", size=10)

    _text(page, 80, 700, "Nguoi lap", size=10)
    _text(page, 280, 700, "Ke toan truong", size=10)
    _text(page, 460, 700, "Chu tai khoan", size=10)
    _text(page, 90, 750, "(Ky, ho ten)", size=9)
    _text(page, 290, 750, "(Ky, ho ten)", size=9)
    _text(page, 465, 750, "(Ky, dong dau)", size=9)

    creation = datetime(2026, 4, 12, 10, 15, 0)
    _set_metadata(
        doc,
        title="UNC202604120001",
        author="VPBank Online Banking",
        producer="VPBank Online Banking",
        creator="VPBank Online Banking",
        creation=creation,
    )
    doc.save(path, deflate=True)
    doc.close()


# ---------------------------------------------------------------------------
# GENUINE 3 — Sao ke (Vietcombank ECMS)
# ---------------------------------------------------------------------------
def make_genuine_statement_1(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    _text(page, 50, 60, "NGAN HANG TMCP NGOAI THUONG VIET NAM (VIETCOMBANK)", size=10, bold=True)
    _text(page, 200, 100, "SAO KE TAI KHOAN", size=15, bold=True)
    _text(page, 220, 120, "ACCOUNT STATEMENT", size=10)

    _text(page, 50, 160, "Chu tai khoan: NGUYEN VAN B", size=10)
    _text(page, 50, 175, "So tai khoan: 0011000123456", size=10)
    _text(page, 50, 190, "Loai tien: VND", size=10)
    _text(page, 50, 205, "Tu ngay: 01/03/2026   Den ngay: 31/03/2026", size=10)
    _text(page, 50, 220, "So du dau ky: 50,000,000 VND", size=10)

    _draw_line(page, 250)
    _text(page, 55, 265, "Ngay", size=10, bold=True)
    _text(page, 130, 265, "Mo ta giao dich", size=10, bold=True)
    _text(page, 340, 265, "Phat sinh no", size=10, bold=True)
    _text(page, 430, 265, "Phat sinh co", size=10, bold=True)
    _text(page, 510, 265, "So du", size=10, bold=True)
    _draw_line(page, 275)

    txs = [
        ("03/03", "Luong thang 02/2026",        "",            "25,000,000", "75,000,000"),
        ("05/03", "TT hoa don dien EVN",        "1,250,000",   "",           "73,750,000"),
        ("08/03", "Chuyen khoan CTY XYZ",       "5,000,000",   "",           "68,750,000"),
        ("12/03", "Nhan CK tu NGUYEN VAN C",    "",            "3,200,000",  "71,950,000"),
        ("15/03", "Rut tien ATM",               "2,000,000",   "",           "69,950,000"),
        ("20/03", "TT the tin dung VCB",        "8,400,000",   "",           "61,550,000"),
        ("25/03", "Phi quan ly tai khoan",      "11,000",      "",           "61,539,000"),
        ("28/03", "Lai tien gui",               "",            "45,000",     "61,584,000"),
    ]
    y = 295
    for t in txs:
        _text(page, 55, y, t[0], size=9); _text(page, 130, y, t[1], size=9)
        _text(page, 340, y, t[2], size=9); _text(page, 430, y, t[3], size=9); _text(page, 510, y, t[4], size=9)
        y += 17
    _draw_line(page, y + 2)
    _text(page, 50, y + 25, "So du cuoi ky / Closing balance: 61,584,000 VND", size=11, bold=True)

    _text(page, 50, 760, "Sao ke duoc tao tu dong tu he thong ECMS - khong can chu ky.", size=8)

    creation = datetime(2026, 4, 1, 8, 0, 0)
    _set_metadata(
        doc,
        title="Sao ke 03/2026",
        author="Vietcombank ECMS",
        producer="Vietcombank ECMS",
        creator="Vietcombank ECMS",
        creation=creation,
    )
    doc.save(path, deflate=True)
    doc.close()


# ---------------------------------------------------------------------------
# GENUINE 4 — Different invoice layout (ReportLab)
# ---------------------------------------------------------------------------
def make_genuine_invoice_2(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    # Right-aligned header
    _text(page, 350, 60, "CONG TY CO PHAN DELTA", size=13, bold=True)
    _text(page, 350, 75, "168 Tran Hung Dao, Q.1, TP.HCM", size=9)
    _text(page, 350, 88, "MST: 0301122334  |  Tel: 028.3822.xxxx", size=9)

    _text(page, 50, 140, "HOA DON BAN HANG", size=16, bold=True)
    _text(page, 50, 160, "Invoice No: DLT-2026-0421", size=10)
    _text(page, 50, 175, "Date: 21/02/2026", size=10)
    _text(page, 350, 160, "Khach hang: HO NGUYEN MINH", size=10)
    _text(page, 350, 175, "Dia chi: 22 Dien Bien Phu, Q.3", size=10)

    _draw_line(page, 210)
    _text(page, 55, 225, "Item", size=10, bold=True)
    _text(page, 280, 225, "Qty", size=10, bold=True)
    _text(page, 350, 225, "Price", size=10, bold=True)
    _text(page, 470, 225, "Subtotal", size=10, bold=True)
    _draw_line(page, 235)

    items = [
        ("Laptop Dell Inspiron 15",          "1", "18,500,000", "18,500,000"),
        ("Chuot khong day Logitech",          "2",    "350,000",    "700,000"),
        ("Tui chong soc 15.6\"",              "1",    "450,000",    "450,000"),
    ]
    y = 255
    for it in items:
        _text(page, 55, y, it[0]); _text(page, 280, y, it[1])
        _text(page, 350, y, it[2]); _text(page, 470, y, it[3])
        y += 18
    _draw_line(page, y + 2)
    _text(page, 350, y + 25, "Tong / Total:", size=11, bold=True)
    _text(page, 470, y + 25, "19,650,000", size=11, bold=True)

    _text(page, 50, 750, "Xin cam on quy khach!", size=10)

    creation = datetime(2026, 2, 21, 14, 45, 0)
    _set_metadata(
        doc,
        title="Invoice DLT-2026-0421",
        author="Delta Corp",
        producer="ReportLab",
        creator="ReportLab",
        creation=creation,
    )
    doc.save(path, deflate=True)
    doc.close()


# ---------------------------------------------------------------------------
# GENUINE 5 — Multi-page invoice (ReportLab)
# ---------------------------------------------------------------------------
def make_genuine_invoice_3(path: Path) -> None:
    doc = fitz.open()

    # Page 1 — cover / summary
    p1 = doc.new_page(width=595, height=842)
    _text(p1, 50, 60, "CONG TY TNHH OMEGA TRADING", size=13, bold=True)
    _text(p1, 50, 75, "MST: 0312987654", size=9)
    _text(p1, 200, 140, "HOA DON TONG HOP", size=15, bold=True)
    _text(p1, 50, 200, "So: OMG-2026-0099", size=10)
    _text(p1, 50, 215, "Ngay: 10/01/2026", size=10)
    _text(p1, 50, 240, "Khach hang: SIEU THI MEGA MART", size=10)
    _text(p1, 50, 255, "Dia chi: KCN Tan Tao, Binh Tan, TP.HCM", size=10)
    _text(p1, 50, 270, "MST: 0305566778", size=10)
    _text(p1, 50, 320, "Tom tat:", size=11, bold=True)
    _text(p1, 50, 340, "- Tong so muc hang: 24", size=10)
    _text(p1, 50, 355, "- Tong gia tri truoc thue: 285,000,000 VND", size=10)
    _text(p1, 50, 370, "- Thue GTGT 10%: 28,500,000 VND", size=10)
    _text(p1, 50, 385, "- TONG THANH TOAN: 313,500,000 VND", size=11, bold=True)
    _text(p1, 50, 820, "Trang 1/3", size=9)

    # Page 2 — detail rows
    p2 = doc.new_page(width=595, height=842)
    _text(p2, 50, 60, "Chi tiet hang hoa (tiep)", size=12, bold=True)
    _draw_line(p2, 90)
    _text(p2, 55, 105, "STT", size=10, bold=True)
    _text(p2, 100, 105, "Mat hang", size=10, bold=True)
    _text(p2, 330, 105, "SL", size=10, bold=True)
    _text(p2, 380, 105, "Don gia", size=10, bold=True)
    _text(p2, 470, 105, "Thanh tien", size=10, bold=True)
    _draw_line(p2, 115)
    rows = [
        ("1",  "Mi tom Hao Hao 30 goi",        "200", "120,000",  "24,000,000"),
        ("2",  "Nuoc mam Nam Ngu 750ml",        "150", "45,000",   "6,750,000"),
        ("3",  "Dau an Tuong An 5L",            "100", "210,000",  "21,000,000"),
        ("4",  "Gao ST25 5kg",                  "300", "180,000",  "54,000,000"),
        ("5",  "Sua TH True Milk 1L (thung)",   "180", "320,000",  "57,600,000"),
        ("6",  "Bot giat OMO 6kg",              "120", "280,000",  "33,600,000"),
        ("7",  "Nuoc giai khat Coca thung",     "150", "180,000",  "27,000,000"),
        ("8",  "Banh keo Kinh Do hop",          "100", "150,000",  "15,000,000"),
    ]
    y = 135
    for r in rows:
        _text(p2, 55, y, r[0]); _text(p2, 100, y, r[1])
        _text(p2, 330, y, r[2]); _text(p2, 380, y, r[3]); _text(p2, 470, y, r[4])
        y += 18
    _text(p2, 50, 820, "Trang 2/3", size=9)

    # Page 3 — totals + signatures
    p3 = doc.new_page(width=595, height=842)
    _text(p3, 50, 60, "Tong hop thanh toan", size=12, bold=True)
    _draw_line(p3, 90)
    _text(p3, 50, 115, "Cong tien hang:", size=11)
    _text(p3, 470, 115, "285,000,000", size=11)
    _text(p3, 50, 135, "Thue GTGT (10%):", size=11)
    _text(p3, 470, 135, "28,500,000", size=11)
    _text(p3, 50, 158, "TONG THANH TOAN:", size=12, bold=True)
    _text(p3, 470, 158, "313,500,000", size=12, bold=True)
    _text(p3, 50, 185, "Bang chu: Ba tram muoi ba trieu nam tram nghin dong chan.", size=10)

    _text(p3, 80, 700, "Nguoi mua hang", size=10)
    _text(p3, 380, 700, "Nguoi ban hang", size=10)
    _text(p3, 95, 740, "(Ky, ho ten)", size=9)
    _text(p3, 395, 740, "(Ky, ho ten)", size=9)
    _text(p3, 50, 820, "Trang 3/3", size=9)

    creation = datetime(2026, 1, 10, 11, 0, 0)
    _set_metadata(
        doc,
        title="Hoa don OMG-2026-0099",
        author="Omega Trading",
        producer="ReportLab",
        creator="ReportLab",
        creation=creation,
    )
    doc.save(path, deflate=True)
    doc.close()


# ---------------------------------------------------------------------------
# FORGED 6 — incremental amount edit (creates 2nd %%EOF + xref chain)
# ---------------------------------------------------------------------------
def make_forged_amount_edited(genuine_src: Path, out: Path) -> None:
    doc = fitz.open(genuine_src)
    page = doc[0]

    # Cover original "35,750,000" total and replace with inflated amount.
    # The original value was placed near y ~ 415 (Tong cong) and 425 area for figure;
    # we redact-by-overpainting (white rect) and write a new figure on top.
    rect_total = fitz.Rect(465, 400, 560, 420)
    page.draw_rect(rect_total, color=(1, 1, 1), fill=(1, 1, 1), width=0)
    page.insert_text(
        fitz.Point(470, 415),
        "135,750,000",
        fontname="hebo",
        fontsize=11,
        color=(0, 0, 0),
    )

    # Incremental save => preserves original xref + appends new one
    # → pdfresurrect equivalent will find >=2 %%EOF markers.
    doc.save(out, incremental=False, deflate=True, encryption=fitz.PDF_ENCRYPT_KEEP) if False else None
    doc.saveIncr() if False else None
    # Easiest robust path: write source bytes, then re-open and saveIncr()
    raw = genuine_src.read_bytes()
    out.write_bytes(raw)
    doc.close()
    doc2 = fitz.open(out)
    p2 = doc2[0]
    p2.draw_rect(rect_total, color=(1, 1, 1), fill=(1, 1, 1), width=0)
    p2.insert_text(
        fitz.Point(470, 415),
        "135,750,000",
        fontname="hebo",
        fontsize=11,
        color=(0, 0, 0),
    )
    doc2.saveIncr()
    doc2.close()


# ---------------------------------------------------------------------------
# FORGED 7 — metadata stripped (full rewrite, empty producer/author)
# ---------------------------------------------------------------------------
def make_forged_metadata_stripped(genuine_src: Path, out: Path) -> None:
    doc = fitz.open(genuine_src)
    # Wipe metadata entirely
    doc.set_metadata(
        {
            "title": "",
            "author": "",
            "subject": "",
            "keywords": "",
            "creator": "",
            "producer": "",
            "creationDate": "",
            "modDate": "",
        }
    )
    # garbage=4 + clean=True forces a full structural rewrite (no incremental remnants)
    doc.save(out, garbage=4, deflate=True, clean=True)
    doc.close()


# ---------------------------------------------------------------------------
# FORGED 8 — producer swapped to "Foxit PhantomPDF" (known editor)
# ---------------------------------------------------------------------------
def make_forged_producer_swapped(genuine_src: Path, out: Path) -> None:
    doc = fitz.open(genuine_src)
    md = doc.metadata or {}
    md["producer"] = "Foxit PhantomPDF"
    md["creator"] = "Foxit PhantomPDF"
    # Keep dates so backdate detector isn't accidentally triggered here.
    doc.set_metadata(md)
    doc.save(out, garbage=4, deflate=True, clean=True)
    doc.close()


# ---------------------------------------------------------------------------
# FORGED 9 — ModDate < CreationDate (broken backdate)
# ---------------------------------------------------------------------------
def make_forged_backdated(genuine_src: Path, out: Path) -> None:
    doc = fitz.open(genuine_src)
    creation = datetime(2026, 2, 21, 14, 45, 0)
    # Mod date is BEFORE creation date — impossible in legitimate workflows.
    mod = creation - timedelta(days=30)
    md = doc.metadata or {}
    md["creationDate"] = _pdf_date(creation)
    md["modDate"] = _pdf_date(mod)
    doc.set_metadata(md)
    doc.save(out, garbage=4, deflate=True, clean=True)
    doc.close()


# ---------------------------------------------------------------------------
# FORGED 10 — multiple incremental revisions (xref chain length >= 3)
# ---------------------------------------------------------------------------
def make_forged_multiple_revisions(genuine_src: Path, out: Path) -> None:
    # Start from a clean copy
    out.write_bytes(genuine_src.read_bytes())

    edits = [
        (0, fitz.Point(50, 400), "Ghi chu sua doi lan 1"),
        (1, fitz.Point(50, 200), "Ghi chu sua doi lan 2"),
        (2, fitz.Point(50, 400), "Ghi chu sua doi lan 3"),
    ]

    for page_idx, point, text in edits:
        d = fitz.open(out)
        page = d[page_idx if page_idx < d.page_count else 0]
        page.insert_text(point, text, fontname="helv", fontsize=8, color=(0.3, 0.3, 0.3))
        d.saveIncr()
        d.close()


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------
def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Genuine
    make_genuine_invoice_1(OUT_DIR / "genuine_invoice_1.pdf")
    make_genuine_unc_1(OUT_DIR / "genuine_unc_1.pdf")
    make_genuine_statement_1(OUT_DIR / "genuine_statement_1.pdf")
    make_genuine_invoice_2(OUT_DIR / "genuine_invoice_2.pdf")
    make_genuine_invoice_3(OUT_DIR / "genuine_invoice_3.pdf")

    # Forged — derived from corresponding genuine sources
    make_forged_amount_edited(
        OUT_DIR / "genuine_invoice_1.pdf",
        OUT_DIR / "forged_amount_edited.pdf",
    )
    make_forged_metadata_stripped(
        OUT_DIR / "genuine_unc_1.pdf",
        OUT_DIR / "forged_metadata_stripped.pdf",
    )
    make_forged_producer_swapped(
        OUT_DIR / "genuine_statement_1.pdf",
        OUT_DIR / "forged_producer_swapped.pdf",
    )
    make_forged_backdated(
        OUT_DIR / "genuine_invoice_2.pdf",
        OUT_DIR / "forged_backdated.pdf",
    )
    make_forged_multiple_revisions(
        OUT_DIR / "genuine_invoice_3.pdf",
        OUT_DIR / "forged_multiple_revisions.pdf",
    )

    # Extension batches — 30 additional Vietnamese demo PDFs.
    try:
        from tests.gen_demo_pdfs_unc import ALL_GENERATORS as UNC_GENS, LABELS_EXTRA as UNC_LABELS
        from tests.gen_demo_pdfs_other import ALL_GENERATORS as OTHER_GENS, LABELS_EXTRA as OTHER_LABELS
        from tests.gen_demo_pdfs_forged_meta import ALL_GENERATORS as FM_GENS, LABELS_EXTRA as FM_LABELS
        from tests.gen_demo_pdfs_forged_advanced import ALL_GENERATORS as FA_GENS, LABELS_EXTRA as FA_LABELS

        for fname, fn in (*UNC_GENS, *OTHER_GENS, *FM_GENS, *FA_GENS):
            try:
                fn(OUT_DIR / fname)
            except Exception as exc:
                print(f"  ⚠️ {fname} failed: {exc}")

        # Merge labels into global LABELS for test_pipeline.py
        LABELS.update(UNC_LABELS)
        LABELS.update(OTHER_LABELS)
        LABELS.update(FM_LABELS)
        LABELS.update(FA_LABELS)
    except ImportError as exc:
        print(f"⚠️ Extension batches not loaded: {exc}")

    print(f"Generated {len(LABELS)} demo PDFs in {OUT_DIR.resolve()}")
    for name, verdict in LABELS.items():
        path = OUT_DIR / name
        size_kb = path.stat().st_size / 1024 if path.exists() else 0
        marker = "✓" if path.exists() else "✗"
        print(f"  {marker} {name:42s} -> {verdict:14s}  ({size_kb:6.1f} KB)")


# Merge extension batch LABELS_EXTRA into LABELS at module load time.
# Called LAST (after all helpers are defined) so circular imports from
# tests.gen_demo_pdfs_unc etc. resolve cleanly.
_merge_extension_labels()


if __name__ == "__main__":
    main()
