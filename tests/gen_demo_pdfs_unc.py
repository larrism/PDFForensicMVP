"""Extension 1 — 8 genuine Vietnamese Ủy Nhiệm Chi (Payment Order) PDFs from major VN banks."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path

import fitz  # PyMuPDF

from tests.gen_demo_pdfs import _pdf_date, _set_metadata, _draw_line, _vn

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Shared layout helper — common UNC body so each generator just supplies data.
# ---------------------------------------------------------------------------
def _render_unc(
    page: fitz.Page,
    *,
    bank_full: str,
    bank_branch: str,
    bank_logo_text: str,
    unc_no: str,
    issued_date_str: str,
    sender_name: str,
    sender_acc: str,
    sender_mst: str,
    sender_bank: str,
    receiver_name: str,
    receiver_acc: str,
    receiver_mst: str,
    receiver_bank: str,
    amount_figures: str,
    amount_words: str,
    description: str,
) -> None:
    # Header — bank identity
    _vn(page, 50, 60, bank_full, size=11, bold=True)
    _vn(page, 50, 76, f"Chi nhánh: {bank_branch}", size=9)
    _vn(page, 50, 90, bank_logo_text, size=8)

    # Title
    _vn(page, 165, 130, "ỦY NHIỆM CHI / PAYMENT ORDER", size=15, bold=True)
    _vn(page, 240, 152, f"Số / No: {unc_no}", size=10)
    _vn(page, 235, 168, f"Ngày / Date: {issued_date_str}", size=10)

    _draw_line(page, 195)

    # Sender block
    _vn(page, 50, 215, "BÊN CHUYỂN TIỀN / SENDER", size=11, bold=True)
    _vn(page, 50, 235, f"Tên đơn vị / Name: {sender_name}", size=10)
    _vn(page, 50, 250, f"Số tài khoản / Account No: {sender_acc}", size=10)
    _vn(page, 50, 265, f"Mã số thuế / Tax ID: {sender_mst}", size=10)
    _vn(page, 50, 280, f"Tại ngân hàng / Bank: {sender_bank}", size=10)

    _draw_line(page, 300)

    # Receiver block
    _vn(page, 50, 320, "BÊN NHẬN TIỀN / RECIPIENT", size=11, bold=True)
    _vn(page, 50, 340, f"Tên đơn vị / Name: {receiver_name}", size=10)
    _vn(page, 50, 355, f"Số tài khoản / Account No: {receiver_acc}", size=10)
    _vn(page, 50, 370, f"Mã số thuế / Tax ID: {receiver_mst}", size=10)
    _vn(page, 50, 385, f"Tại ngân hàng / Bank: {receiver_bank}", size=10)

    _draw_line(page, 405)

    # Amount block
    _vn(page, 50, 425, "SỐ TIỀN / AMOUNT", size=11, bold=True)
    _vn(page, 50, 445, f"Bằng số / In figures: {amount_figures} VND", size=12, bold=True)
    _vn(page, 50, 463, f"Bằng chữ / In words: {amount_words}", size=10)

    _draw_line(page, 485)

    # Description
    _vn(page, 50, 505, "NỘI DUNG CHUYỂN KHOẢN / DESCRIPTION", size=11, bold=True)
    _vn(page, 50, 525, description, size=10)

    # Signatures row
    _vn(page, 70, 690, "Kế toán trưởng", size=10, bold=True)
    _vn(page, 250, 690, "Chủ tài khoản", size=10, bold=True)
    _vn(page, 430, 690, "Ngân hàng phục vụ", size=10, bold=True)

    _vn(page, 80, 710, "(Ký, ghi rõ họ tên)", size=8)
    _vn(page, 260, 710, "(Ký, ghi rõ họ tên,", size=8)
    _vn(page, 275, 722, "đóng dấu)", size=8)
    _vn(page, 445, 710, "(Ký, đóng dấu)", size=8)

    # Stamp placeholders
    page.draw_circle(fitz.Point(310, 770), 32, color=(0.75, 0.1, 0.1), width=0.8)
    _vn(page, 290, 770, "ĐÃ DUYỆT", size=7, bold=True)
    _vn(page, 286, 780, "(con dấu)", size=6)

    # Footer
    _vn(page, 50, 815, "Chứng từ được lập theo mẫu của Ngân hàng Nhà nước Việt Nam.", size=7)


# ---------------------------------------------------------------------------
# 1 — Vietcombank UNC 50M to supplier "Công ty TNHH Phú Mỹ Hưng"
# ---------------------------------------------------------------------------
def make_genuine_unc_vcb_1(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _render_unc(
            page,
            bank_full="NGÂN HÀNG TMCP NGOẠI THƯƠNG VIỆT NAM (VIETCOMBANK)",
            bank_branch="Chi nhánh TP. Hồ Chí Minh",
            bank_logo_text="Hội sở chính: 198 Trần Quang Khải, Hoàn Kiếm, Hà Nội",
            unc_no="UNC-VCB-20251015-00231",
            issued_date_str="15/10/2025",
            sender_name="CTCP Thực Phẩm Hữu Cơ Việt Nam",
            sender_acc="0071001234567",
            sender_mst="0312456789",
            sender_bank="Vietcombank - CN TP. HCM",
            receiver_name="Công ty TNHH Phú Mỹ Hưng",
            receiver_acc="0071009988776",
            receiver_mst="0301122334",
            receiver_bank="Vietcombank - CN Quận 7",
            amount_figures="50,000,000",
            amount_words="Năm mươi triệu đồng chẵn.",
            description="Thanh toán hợp đồng cung cấp nguyên liệu số HD-2025-0987 ngày 01/10/2025.",
        )
        creation = datetime(2025, 10, 15, 9, 30, 12)
        _set_metadata(
            doc,
            title="UNC-VCB-20251015-00231",
            author="Vietcombank ECMS",
            producer="Vietcombank ECMS",
            creator="Vietcombank ECMS",
            creation=creation,
            mod=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:
        logger.error("make_genuine_unc_vcb_1 failed: %s", exc)


# ---------------------------------------------------------------------------
# 2 — Vietcombank UNC 25M salary transfer
# ---------------------------------------------------------------------------
def make_genuine_unc_vcb_2(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _render_unc(
            page,
            bank_full="NGÂN HÀNG TMCP NGOẠI THƯƠNG VIỆT NAM (VIETCOMBANK)",
            bank_branch="Chi nhánh Hà Nội",
            bank_logo_text="Hội sở chính: 198 Trần Quang Khải, Hoàn Kiếm, Hà Nội",
            unc_no="UNC-VCB-20260131-00514",
            issued_date_str="31/01/2026",
            sender_name="CTCP Giáo Dục Hoa Sen",
            sender_acc="0451000223344",
            sender_mst="0105998877",
            sender_bank="Vietcombank - CN Hà Nội",
            receiver_name="Nguyễn Thị Lan Anh",
            receiver_acc="0451000667788",
            receiver_mst="—",
            receiver_bank="Vietcombank - CN Hà Đông",
            amount_figures="25,000,000",
            amount_words="Hai mươi lăm triệu đồng chẵn.",
            description="Chi trả lương tháng 01/2026 cho cán bộ nhân viên (Bảng lương kèm theo).",
        )
        creation = datetime(2026, 1, 31, 16, 5, 44)
        _set_metadata(
            doc,
            title="UNC-VCB-20260131-00514",
            author="Vietcombank ECMS",
            producer="Vietcombank ECMS",
            creator="Vietcombank ECMS",
            creation=creation,
            mod=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:
        logger.error("make_genuine_unc_vcb_2 failed: %s", exc)


# ---------------------------------------------------------------------------
# 3 — BIDV UNC 120M payment to "CTCP Vận Tải Bắc Nam"
# ---------------------------------------------------------------------------
def make_genuine_unc_bidv_1(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _render_unc(
            page,
            bank_full="NGÂN HÀNG TMCP ĐẦU TƯ VÀ PHÁT TRIỂN VIỆT NAM (BIDV)",
            bank_branch="Chi nhánh Sở Giao Dịch 1",
            bank_logo_text="Tháp BIDV, 35 Hàng Vôi, Hoàn Kiếm, Hà Nội",
            unc_no="UNC-BIDV-20251128-04421",
            issued_date_str="28/11/2025",
            sender_name="Công ty TNHH Xuất Nhập Khẩu Hoàng Gia",
            sender_acc="21010002211988",
            sender_mst="0314557722",
            sender_bank="BIDV - CN Sở Giao Dịch 1",
            receiver_name="CTCP Vận Tải Bắc Nam",
            receiver_acc="21010005566778",
            receiver_mst="0302998811",
            receiver_bank="BIDV - CN Đà Nẵng",
            amount_figures="120,000,000",
            amount_words="Một trăm hai mươi triệu đồng chẵn.",
            description="Thanh toán cước vận chuyển container lô hàng tháng 11/2025 - Hợp đồng số VT-2025-118.",
        )
        creation = datetime(2025, 11, 28, 10, 47, 28)
        _set_metadata(
            doc,
            title="UNC-BIDV-20251128-04421",
            author="BIDV iBank Export Service",
            producer="BIDV iBank Export Service 3.1",
            creator="BIDV iBank Export Service 3.1",
            creation=creation,
            mod=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:
        logger.error("make_genuine_unc_bidv_1 failed: %s", exc)


# ---------------------------------------------------------------------------
# 4 — Techcombank UNC 8M tax payment
# ---------------------------------------------------------------------------
def make_genuine_unc_tcb_1(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _render_unc(
            page,
            bank_full="NGÂN HÀNG TMCP KỸ THƯƠNG VIỆT NAM (TECHCOMBANK)",
            bank_branch="Chi nhánh Cộng Hòa",
            bank_logo_text="191 Bà Triệu, Hai Bà Trưng, Hà Nội",
            unc_no="UNC-TCB-20260208-00876",
            issued_date_str="08/02/2026",
            sender_name="Công ty TNHH Thương Mại Sao Mai",
            sender_acc="19036001234567",
            sender_mst="0316778899",
            sender_bank="Techcombank - CN Cộng Hòa",
            receiver_name="Kho Bạc Nhà Nước TP. Hồ Chí Minh",
            receiver_acc="7111101100025",
            receiver_mst="—",
            receiver_bank="Sở Giao Dịch Kho Bạc Nhà Nước",
            amount_figures="8,000,000",
            amount_words="Tám triệu đồng chẵn.",
            description="Nộp thuế GTGT tháng 01/2026 - Mã chương 754, tiểu mục 1701. Tờ khai số 20260131-VAT.",
        )
        creation = datetime(2026, 2, 8, 14, 12, 5)
        _set_metadata(
            doc,
            title="UNC-TCB-20260208-00876",
            author="Techcombank Internet Banking",
            producer="Techcombank Internet Banking 2024",
            creator="Techcombank Internet Banking 2024",
            creation=creation,
            mod=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:
        logger.error("make_genuine_unc_tcb_1 failed: %s", exc)


# ---------------------------------------------------------------------------
# 5 — MBBank UNC 200M equipment purchase
# ---------------------------------------------------------------------------
def make_genuine_unc_mb_1(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _render_unc(
            page,
            bank_full="NGÂN HÀNG TMCP QUÂN ĐỘI (MBBANK)",
            bank_branch="Chi nhánh Điện Biên Phủ",
            bank_logo_text="Tòa nhà MB, 18 Lê Văn Lương, Thanh Xuân, Hà Nội",
            unc_no="UNC-MB-20251212-00193",
            issued_date_str="12/12/2025",
            sender_name="CTCP Sản Xuất Cơ Khí Đại Việt",
            sender_acc="0050099887766",
            sender_mst="0318112233",
            sender_bank="MBBank - CN Điện Biên Phủ",
            receiver_name="Công ty TNHH Thiết Bị Công Nghiệp Phương Đông",
            receiver_acc="0050011223344",
            receiver_mst="0305667788",
            receiver_bank="MBBank - CN Bình Dương",
            amount_figures="200,000,000",
            amount_words="Hai trăm triệu đồng chẵn.",
            description="Thanh toán tiền mua máy CNC theo hợp đồng số HD-PĐ-2025-052 ngày 15/11/2025.",
        )
        creation = datetime(2025, 12, 12, 11, 23, 41)
        _set_metadata(
            doc,
            title="UNC-MB-20251212-00193",
            author="MBBank Internet Banking",
            producer="MBBank Internet Banking",
            creator="MBBank Internet Banking",
            creation=creation,
            mod=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:
        logger.error("make_genuine_unc_mb_1 failed: %s", exc)


# ---------------------------------------------------------------------------
# 6 — VPBank UNC 15M printing services
# ---------------------------------------------------------------------------
def make_genuine_unc_vpb_1(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _render_unc(
            page,
            bank_full="NGÂN HÀNG TMCP VIỆT NAM THỊNH VƯỢNG (VPBANK)",
            bank_branch="Chi nhánh Sài Gòn",
            bank_logo_text="89 Láng Hạ, Đống Đa, Hà Nội",
            unc_no="UNC-VPB-20260305-00642",
            issued_date_str="05/03/2026",
            sender_name="Công ty TNHH Truyền Thông Ánh Dương",
            sender_acc="178820001119988",
            sender_mst="0314889900",
            sender_bank="VPBank - CN Sài Gòn",
            receiver_name="CTCP In Ấn Quang Minh",
            receiver_acc="178820009998877",
            receiver_mst="0303445566",
            receiver_bank="VPBank - CN Tân Bình",
            amount_figures="15,000,000",
            amount_words="Mười lăm triệu đồng chẵn.",
            description="Thanh toán dịch vụ in ấn catalog quý I/2026 - Hóa đơn số 0001234 ngày 28/02/2026.",
        )
        creation = datetime(2026, 3, 5, 9, 18, 33)
        _set_metadata(
            doc,
            title="UNC-VPB-20260305-00642",
            author="VPBank Online Banking",
            producer="VPBank Online Banking 2.4",
            creator="VPBank Online Banking 2.4",
            creation=creation,
            mod=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:
        logger.error("make_genuine_unc_vpb_1 failed: %s", exc)


# ---------------------------------------------------------------------------
# 7 — ACB UNC 75M consulting fee
# ---------------------------------------------------------------------------
def make_genuine_unc_acb_1(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _render_unc(
            page,
            bank_full="NGÂN HÀNG TMCP Á CHÂU (ACB)",
            bank_branch="Chi nhánh Lê Lai",
            bank_logo_text="442 Nguyễn Thị Minh Khai, P.05, Q.3, TP. HCM",
            unc_no="UNC-ACB-20260120-00908",
            issued_date_str="20/01/2026",
            sender_name="CTCP Bất Động Sản Thiên Phú",
            sender_acc="225700123456789",
            sender_mst="0315778822",
            sender_bank="ACB - CN Lê Lai",
            receiver_name="Công ty TNHH Tư Vấn Luật Bình An",
            receiver_acc="225700987654321",
            receiver_mst="0307889911",
            receiver_bank="ACB - CN Phú Nhuận",
            amount_figures="75,000,000",
            amount_words="Bảy mươi lăm triệu đồng chẵn.",
            description="Thanh toán phí tư vấn pháp lý dự án Khu Đô Thị Thiên Phú - Hợp đồng TV-2026-007.",
        )
        creation = datetime(2026, 1, 20, 15, 42, 18)
        _set_metadata(
            doc,
            title="UNC-ACB-20260120-00908",
            author="ACB Online",
            producer="ACB Online 3.0",
            creator="ACB Online 3.0",
            creation=creation,
            mod=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:
        logger.error("make_genuine_unc_acb_1 failed: %s", exc)


# ---------------------------------------------------------------------------
# 8 — Sacombank UNC 45M raw material purchase
# ---------------------------------------------------------------------------
def make_genuine_unc_sacb_1(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _render_unc(
            page,
            bank_full="NGÂN HÀNG TMCP SÀI GÒN THƯƠNG TÍN (SACOMBANK)",
            bank_branch="Chi nhánh Tân Bình",
            bank_logo_text="266-268 Nam Kỳ Khởi Nghĩa, P.08, Q.3, TP. HCM",
            unc_no="UNC-STB-20260218-00355",
            issued_date_str="18/02/2026",
            sender_name="CTCP Dệt May Sài Thành",
            sender_acc="060099887766554",
            sender_mst="0316002288",
            sender_bank="Sacombank - CN Tân Bình",
            receiver_name="Công ty TNHH Sợi Việt Phát",
            receiver_acc="060011223344556",
            receiver_mst="0304556677",
            receiver_bank="Sacombank - CN Bình Dương",
            amount_figures="45,000,000",
            amount_words="Bốn mươi lăm triệu đồng chẵn.",
            description="Thanh toán tiền mua sợi cotton CT-40 lô hàng tháng 02/2026 - Hợp đồng NL-2026-021.",
        )
        creation = datetime(2026, 2, 18, 10, 7, 52)
        _set_metadata(
            doc,
            title="UNC-STB-20260218-00355",
            author="Sacombank Online Banking",
            producer="Sacombank Online Banking",
            creator="Sacombank Online Banking",
            creation=creation,
            mod=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:
        logger.error("make_genuine_unc_sacb_1 failed: %s", exc)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
LABELS_EXTRA: dict[str, str] = {
    "genuine_unc_vcb_1.pdf": "clean",
    "genuine_unc_vcb_2.pdf": "clean",
    "genuine_unc_bidv_1.pdf": "clean",
    "genuine_unc_tcb_1.pdf": "clean",
    "genuine_unc_mb_1.pdf": "clean",
    "genuine_unc_vpb_1.pdf": "clean",
    "genuine_unc_acb_1.pdf": "clean",
    "genuine_unc_sacb_1.pdf": "clean",
}

ALL_GENERATORS: list[tuple[str, callable]] = [
    ("genuine_unc_vcb_1.pdf", make_genuine_unc_vcb_1),
    ("genuine_unc_vcb_2.pdf", make_genuine_unc_vcb_2),
    ("genuine_unc_bidv_1.pdf", make_genuine_unc_bidv_1),
    ("genuine_unc_tcb_1.pdf", make_genuine_unc_tcb_1),
    ("genuine_unc_mb_1.pdf", make_genuine_unc_mb_1),
    ("genuine_unc_vpb_1.pdf", make_genuine_unc_vpb_1),
    ("genuine_unc_acb_1.pdf", make_genuine_unc_acb_1),
    ("genuine_unc_sacb_1.pdf", make_genuine_unc_sacb_1),
]


def register(out_dir: Path) -> None:
    """Run every UNC generator, writing PDFs into ``out_dir``.

    Each generator is wrapped in try/except internally so a single failure
    won't halt the batch. The orchestrator can iterate ALL_GENERATORS to
    introspect the produced filenames.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, gen in ALL_GENERATORS:
        try:
            gen(out_dir / filename)
        except Exception as exc:
            logger.error("register: %s failed: %s", filename, exc)
