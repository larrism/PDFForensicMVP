"""Extension 2 — 7 genuine Vietnamese bank/business documents (sao kê, hoá đơn, phiếu thu/chi, hợp đồng)."""
from __future__ import annotations
from datetime import datetime, timedelta
from pathlib import Path
import fitz
from tests.gen_demo_pdfs import _pdf_date, _set_metadata, _draw_line, _vn


# ---------------------------------------------------------------------------
# GENUINE 1 — Sao kê Vietcombank 2 trang, 10 giao dịch
# ---------------------------------------------------------------------------
def make_genuine_statement_vcb_full(path: Path) -> None:
    try:
        doc = fitz.open()
        # ---- Page 1 ----
        page = doc.new_page(width=595, height=842)

        _vn(page, 50, 60, "NGÂN HÀNG TMCP NGOẠI THƯƠNG VIỆT NAM (VIETCOMBANK)", size=11, bold=True)
        _vn(page, 50, 76, "Chi nhánh: TP. Hồ Chí Minh", size=9)
        _vn(page, 50, 90, "Địa chỉ: 198 Trần Quang Khải, P. Tân Định, Q.1, TP. HCM", size=9)

        _vn(page, 180, 130, "SAO KÊ TÀI KHOẢN THANH TOÁN", size=14, bold=True)
        _vn(page, 230, 150, "(Account Statement)", size=9)

        _vn(page, 50, 185, "Chủ tài khoản: CTCP THỰC PHẨM HỮU CƠ VIỆT NAM", size=10)
        _vn(page, 50, 200, "Số tài khoản: 0071000123456", size=10)
        _vn(page, 50, 215, "Loại tiền: VND", size=10)
        _vn(page, 50, 230, "Kỳ sao kê: 01/03/2026 - 31/03/2026", size=10)
        _vn(page, 50, 245, "Số dư đầu kỳ: 285,420,000 VND", size=10)

        _draw_line(page, 275)
        _vn(page, 55, 290, "Ngày", size=10, bold=True)
        _vn(page, 115, 290, "Diễn giải", size=10, bold=True)
        _vn(page, 320, 290, "Số tiền ghi nợ", size=10, bold=True)
        _vn(page, 420, 290, "Số tiền ghi có", size=10, bold=True)
        _vn(page, 500, 290, "Số dư", size=10, bold=True)
        _draw_line(page, 300)

        rows_p1 = [
            ("02/03", "Thu tiền hàng - Cty TNHH WinMart", "", "85,200,000", "370,620,000"),
            ("05/03", "Thanh toán điện EVN HCMC", "12,450,000", "", "358,170,000"),
            ("07/03", "Phí dịch vụ ngân hàng", "55,000", "", "358,115,000"),
            ("10/03", "Chuyển khoản - Cty TNHH An Phú", "", "42,800,000", "400,915,000"),
            ("12/03", "Trả lương nhân viên T2/2026", "128,500,000", "", "272,415,000"),
            ("15/03", "Thu tiền hàng - Siêu thị Co.opmart", "", "67,300,000", "339,715,000"),
        ]
        y = 320
        for r in rows_p1:
            _vn(page, 55, y, r[0], size=9)
            _vn(page, 115, y, r[1], size=9)
            _vn(page, 320, y, r[2], size=9)
            _vn(page, 420, y, r[3], size=9)
            _vn(page, 500, y, r[4], size=9)
            y += 18

        _draw_line(page, y + 4)
        _vn(page, 50, 800, "Trang 1/2", size=8)

        # ---- Page 2 ----
        page2 = doc.new_page(width=595, height=842)
        _vn(page2, 50, 60, "SAO KÊ TÀI KHOẢN (tiếp theo)", size=11, bold=True)
        _vn(page2, 50, 78, "Số tài khoản: 0071000123456", size=9)

        _draw_line(page2, 100)
        _vn(page2, 55, 115, "Ngày", size=10, bold=True)
        _vn(page2, 115, 115, "Diễn giải", size=10, bold=True)
        _vn(page2, 320, 115, "Số tiền ghi nợ", size=10, bold=True)
        _vn(page2, 420, 115, "Số tiền ghi có", size=10, bold=True)
        _vn(page2, 500, 115, "Số dư", size=10, bold=True)
        _draw_line(page2, 125)

        rows_p2 = [
            ("18/03", "Thanh toán hóa đơn nước SAWACO", "3,820,000", "", "335,895,000"),
            ("22/03", "Thu tiền hàng - Cty CP Thực Phẩm Sài Gòn", "", "95,600,000", "431,495,000"),
            ("25/03", "Nộp thuế GTGT T2/2026 - KBNN Q1", "28,400,000", "", "403,095,000"),
            ("31/03", "Tiền lãi tài khoản thanh toán", "", "62,500", "403,157,500"),
        ]
        y = 145
        for r in rows_p2:
            _vn(page2, 55, y, r[0], size=9)
            _vn(page2, 115, y, r[1], size=9)
            _vn(page2, 320, y, r[2], size=9)
            _vn(page2, 420, y, r[3], size=9)
            _vn(page2, 500, y, r[4], size=9)
            y += 18

        _draw_line(page2, y + 4)

        # Balance summary
        _vn(page2, 50, y + 35, "TỔNG HỢP KỲ SAO KÊ", size=11, bold=True)
        _vn(page2, 50, y + 55, "Số dư đầu kỳ:", size=10)
        _vn(page2, 350, y + 55, "285,420,000 VND", size=10)
        _vn(page2, 50, y + 72, "Tổng phát sinh ghi nợ:", size=10)
        _vn(page2, 350, y + 72, "173,225,000 VND", size=10)
        _vn(page2, 50, y + 89, "Tổng phát sinh ghi có:", size=10)
        _vn(page2, 350, y + 89, "290,962,500 VND", size=10)
        _vn(page2, 50, y + 106, "Số dư cuối kỳ:", size=11, bold=True)
        _vn(page2, 350, y + 106, "403,157,500 VND", size=11, bold=True)

        _vn(page2, 50, 750, "Sao kê được lập tự động bởi hệ thống Vietcombank ECMS.", size=8)
        _vn(page2, 50, 765, "Mọi thắc mắc vui lòng liên hệ tổng đài 1900 545413.", size=8)
        _vn(page2, 50, 800, "Trang 2/2", size=8)

        creation = datetime(2026, 4, 1, 8, 15, 0)
        _set_metadata(
            doc,
            title="Sao ke tai khoan 0071000123456 - T3.2026",
            author="Vietcombank",
            producer="Vietcombank ECMS",
            creator="Vietcombank ECMS",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as e:
        print(f"[warn] make_genuine_statement_vcb_full failed: {e}")


# ---------------------------------------------------------------------------
# GENUINE 2 — Sao kê BIDV 1 trang, 5 giao dịch
# ---------------------------------------------------------------------------
def make_genuine_statement_bidv_short(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)

        _vn(page, 50, 60, "NGÂN HÀNG TMCP ĐẦU TƯ VÀ PHÁT TRIỂN VIỆT NAM (BIDV)", size=11, bold=True)
        _vn(page, 50, 76, "Chi nhánh: Hà Nội", size=9)
        _vn(page, 50, 90, "Địa chỉ: 35 Hàng Vôi, P. Lý Thái Tổ, Q. Hoàn Kiếm, TP. Hà Nội", size=9)

        _vn(page, 200, 130, "SAO KÊ TÀI KHOẢN", size=14, bold=True)

        _vn(page, 50, 180, "Chủ tài khoản: NGUYỄN VĂN AN", size=10)
        _vn(page, 50, 195, "Số tài khoản: 21010001234567", size=10)
        _vn(page, 50, 210, "Loại tiền: VND", size=10)
        _vn(page, 50, 225, "Kỳ sao kê: 01/02/2026 - 28/02/2026", size=10)
        _vn(page, 50, 240, "Số dư đầu kỳ: 45,820,000 VND", size=10)

        _draw_line(page, 270)
        _vn(page, 55, 285, "Ngày", size=10, bold=True)
        _vn(page, 115, 285, "Diễn giải", size=10, bold=True)
        _vn(page, 320, 285, "Ghi nợ", size=10, bold=True)
        _vn(page, 400, 285, "Ghi có", size=10, bold=True)
        _vn(page, 490, 285, "Số dư", size=10, bold=True)
        _draw_line(page, 295)

        rows = [
            ("03/02", "Nhận lương tháng 1/2026", "", "22,500,000", "68,320,000"),
            ("08/02", "Thanh toán tiền điện EVN", "1,820,000", "", "66,500,000"),
            ("15/02", "Chuyển khoản học phí - ĐH Bách Khoa", "8,500,000", "", "58,000,000"),
            ("20/02", "Rút tiền mặt ATM CN BIDV Cầu Giấy", "3,000,000", "", "55,000,000"),
            ("28/02", "Lãi tiền gửi không kỳ hạn", "", "4,580", "55,004,580"),
        ]
        y = 315
        for r in rows:
            _vn(page, 55, y, r[0], size=10)
            _vn(page, 115, y, r[1], size=10)
            _vn(page, 320, y, r[2], size=10)
            _vn(page, 400, y, r[3], size=10)
            _vn(page, 490, y, r[4], size=10)
            y += 20

        _draw_line(page, y + 5)
        _vn(page, 50, y + 30, "Số dư cuối kỳ:", size=11, bold=True)
        _vn(page, 400, y + 30, "55,004,580 VND", size=11, bold=True)

        _vn(page, 50, 760, "Sao kê được tạo bởi BIDV iBank Export Service.", size=8)
        _vn(page, 50, 775, "Hotline hỗ trợ: 1900 9247.", size=8)

        creation = datetime(2026, 3, 1, 9, 0, 0)
        _set_metadata(
            doc,
            title="Sao ke BIDV 21010001234567 - T2.2026",
            author="BIDV",
            producer="BIDV iBank Export Service",
            creator="BIDV iBank Export Service",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as e:
        print(f"[warn] make_genuine_statement_bidv_short failed: {e}")


# ---------------------------------------------------------------------------
# GENUINE 3 — Hoá đơn GTGT thực phẩm hữu cơ → WinMart, 4 items
# ---------------------------------------------------------------------------
def make_genuine_invoice_food(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)

        _vn(page, 50, 60, "CTCP THỰC PHẨM HỮU CƠ VIỆT NAM", size=13, bold=True)
        _vn(page, 50, 78, "Địa chỉ: Số 88 Đường Cộng Hòa, P.13, Q. Tân Bình, TP. HCM", size=9)
        _vn(page, 50, 92, "MST: 0314567890   -   Điện thoại: (028) 3812 4567", size=9)

        _vn(page, 170, 130, "HOÁ ĐƠN GIÁ TRỊ GIA TĂNG", size=15, bold=True)
        _vn(page, 235, 150, "(VAT Invoice)", size=9)

        _vn(page, 50, 185, "Số hoá đơn: 00045678", size=10)
        _vn(page, 300, 185, "Mẫu số: 01GTKT0/001", size=10)
        _vn(page, 50, 200, "Ngày: 22/10/2025", size=10)
        _vn(page, 300, 200, "Ký hiệu: AB/25E", size=10)

        _vn(page, 50, 240, "Khách hàng: CTCP SIÊU THỊ WINMART", size=10)
        _vn(page, 50, 255, "Địa chỉ: 458 Minh Khai, P. Vĩnh Tuy, Q. Hai Bà Trưng, TP. Hà Nội", size=10)
        _vn(page, 50, 270, "MST: 0107754359", size=10)
        _vn(page, 50, 285, "Hình thức thanh toán: Chuyển khoản", size=10)

        _draw_line(page, 315)
        _vn(page, 55, 330, "STT", size=10, bold=True)
        _vn(page, 95, 330, "Tên hàng hoá", size=10, bold=True)
        _vn(page, 290, 330, "ĐVT", size=10, bold=True)
        _vn(page, 335, 330, "SL", size=10, bold=True)
        _vn(page, 380, 330, "Đơn giá", size=10, bold=True)
        _vn(page, 480, 330, "Thành tiền", size=10, bold=True)
        _draw_line(page, 340)

        rows = [
            ("1", "Rau cải bó xôi hữu cơ 300g", "Gói", "500", "28,000", "14,000,000"),
            ("2", "Cà chua bi hữu cơ 500g", "Hộp", "300", "45,000", "13,500,000"),
            ("3", "Gạo lứt hữu cơ ST25 5kg", "Túi", "150", "185,000", "27,750,000"),
            ("4", "Trứng gà ác hữu cơ vỉ 10", "Vỉ", "200", "55,000", "11,000,000"),
        ]
        y = 360
        for r in rows:
            _vn(page, 55, y, r[0], size=10)
            _vn(page, 95, y, r[1], size=10)
            _vn(page, 290, y, r[2], size=10)
            _vn(page, 335, y, r[3], size=10)
            _vn(page, 380, y, r[4], size=10)
            _vn(page, 480, y, r[5], size=10)
            y += 20

        _draw_line(page, y + 5)
        _vn(page, 380, y + 25, "Cộng tiền hàng:", size=10)
        _vn(page, 480, y + 25, "66,250,000", size=10)
        _vn(page, 380, y + 42, "Thuế GTGT (8%):", size=10)
        _vn(page, 480, y + 42, "5,300,000", size=10)
        _vn(page, 380, y + 60, "Tổng cộng:", size=11, bold=True)
        _vn(page, 480, y + 60, "71,550,000", size=11, bold=True)

        _vn(page, 50, y + 95, "Bằng chữ: Bảy mươi mốt triệu năm trăm năm mươi nghìn đồng chẵn.", size=10)

        _vn(page, 80, 750, "Người mua hàng", size=10)
        _vn(page, 380, 750, "Người bán hàng", size=10)
        _vn(page, 95, 790, "(Ký, họ tên)", size=9)
        _vn(page, 395, 790, "(Ký, họ tên)", size=9)

        creation = datetime(2025, 10, 22, 14, 30, 0)
        _set_metadata(
            doc,
            title="Hoa don GTGT 00045678",
            author="CTCP Thuc Pham Huu Co Viet Nam",
            producer="iText 7.2.0",
            creator="iText 7.2.0",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as e:
        print(f"[warn] make_genuine_invoice_food failed: {e}")


# ---------------------------------------------------------------------------
# GENUINE 4 — Hoá đơn dịch vụ phần mềm 3 trang
# ---------------------------------------------------------------------------
def make_genuine_invoice_tech(path: Path) -> None:
    try:
        doc = fitz.open()

        # ---- Page 1: header + summary ----
        page = doc.new_page(width=595, height=842)
        _vn(page, 50, 60, "CÔNG TY TNHH GIẢI PHÁP CÔNG NGHỆ FPT", size=13, bold=True)
        _vn(page, 50, 78, "Địa chỉ: Tòa nhà FPT Tower, 10 Phạm Văn Bạch, Cầu Giấy, Hà Nội", size=9)
        _vn(page, 50, 92, "MST: 0101248141   -   Hotline: 1900 6600", size=9)

        _vn(page, 170, 130, "HOÁ ĐƠN DỊCH VỤ PHẦN MỀM", size=14, bold=True)

        _vn(page, 50, 175, "Số hoá đơn: SW-2025-11-00234", size=10)
        _vn(page, 300, 175, "Ngày phát hành: 18/11/2025", size=10)
        _vn(page, 50, 190, "Ký hiệu: FS/25E", size=10)
        _vn(page, 300, 190, "Mẫu số: 01GTKT0/001", size=10)

        _vn(page, 50, 225, "Khách hàng: CÔNG TY CP TẬP ĐOÀN NHÔM ĐÔNG ANH", size=10, bold=True)
        _vn(page, 50, 240, "Địa chỉ: Khu CN Đông Anh, P. Đông Anh, TP. Hà Nội", size=10)
        _vn(page, 50, 255, "MST: 0102345678", size=10)
        _vn(page, 50, 270, "Người liên hệ: Phạm Minh Quang - Giám đốc CNTT", size=10)

        _vn(page, 50, 310, "TÓM TẮT GÓI DỊCH VỤ:", size=11, bold=True)
        _draw_line(page, 320)
        _vn(page, 55, 340, "- Triển khai hệ thống ERP cho dây chuyền sản xuất nhôm", size=10)
        _vn(page, 55, 360, "- Tích hợp module kế toán theo TT 200/2014/TT-BTC", size=10)
        _vn(page, 55, 380, "- Đào tạo 25 nhân sự vận hành hệ thống", size=10)
        _vn(page, 55, 400, "- Bảo hành và hỗ trợ kỹ thuật 12 tháng", size=10)

        _vn(page, 50, 450, "TỔNG GIÁ TRỊ HỢP ĐỒNG: 480,000,000 VND (chưa VAT)", size=12, bold=True)

        _vn(page, 50, 800, "Trang 1/3", size=8)

        # ---- Page 2: chi tiết hạng mục ----
        page2 = doc.new_page(width=595, height=842)
        _vn(page2, 50, 60, "CHI TIẾT HẠNG MỤC DỊCH VỤ", size=12, bold=True)

        _draw_line(page2, 95)
        _vn(page2, 55, 110, "STT", size=10, bold=True)
        _vn(page2, 95, 110, "Mô tả dịch vụ", size=10, bold=True)
        _vn(page2, 350, 110, "Số lượng", size=10, bold=True)
        _vn(page2, 420, 110, "Đơn giá", size=10, bold=True)
        _vn(page2, 500, 110, "Thành tiền", size=10, bold=True)
        _draw_line(page2, 120)

        rows = [
            ("1", "License phần mềm ERP - 50 user", "1", "180,000,000", "180,000,000"),
            ("2", "Triển khai module Sản xuất", "1", "85,000,000", "85,000,000"),
            ("3", "Triển khai module Kế toán", "1", "65,000,000", "65,000,000"),
            ("4", "Triển khai module Kho - Xuất nhập", "1", "60,000,000", "60,000,000"),
            ("5", "Đào tạo người dùng (gói 25 người)", "1", "30,000,000", "30,000,000"),
            ("6", "Bảo hành kỹ thuật 12 tháng", "1", "60,000,000", "60,000,000"),
        ]
        y = 140
        for r in rows:
            _vn(page2, 55, y, r[0], size=10)
            _vn(page2, 95, y, r[1], size=10)
            _vn(page2, 360, y, r[2], size=10)
            _vn(page2, 420, y, r[3], size=10)
            _vn(page2, 500, y, r[4], size=10)
            y += 20

        _draw_line(page2, y + 5)
        _vn(page2, 50, 800, "Trang 2/3", size=8)

        # ---- Page 3: thanh toán + chữ ký ----
        page3 = doc.new_page(width=595, height=842)
        _vn(page3, 50, 60, "TỔNG HỢP THANH TOÁN", size=12, bold=True)

        _vn(page3, 50, 110, "Cộng tiền dịch vụ:", size=11)
        _vn(page3, 400, 110, "480,000,000 VND", size=11)
        _vn(page3, 50, 130, "Thuế GTGT (10%):", size=11)
        _vn(page3, 400, 130, "48,000,000 VND", size=11)
        _draw_line(page3, 150)
        _vn(page3, 50, 170, "Tổng cộng phải thanh toán:", size=12, bold=True)
        _vn(page3, 400, 170, "528,000,000 VND", size=12, bold=True)

        _vn(page3, 50, 215, "Bằng chữ: Năm trăm hai mươi tám triệu đồng chẵn.", size=10)

        _vn(page3, 50, 260, "Hình thức thanh toán: Chuyển khoản", size=10)
        _vn(page3, 50, 280, "Tài khoản nhận: 0011004567890 - Vietcombank CN Hà Nội", size=10)
        _vn(page3, 50, 300, "Chủ TK: Công ty TNHH Giải pháp Công nghệ FPT", size=10)

        _vn(page3, 80, 700, "Người mua hàng", size=10)
        _vn(page3, 380, 700, "Người bán hàng", size=10)
        _vn(page3, 95, 740, "(Ký, họ tên)", size=9)
        _vn(page3, 395, 740, "(Ký, họ tên)", size=9)

        _vn(page3, 50, 800, "Trang 3/3", size=8)

        creation = datetime(2025, 11, 18, 10, 45, 0)
        _set_metadata(
            doc,
            title="Hoa don dich vu phan mem SW-2025-11-00234",
            author="FPT Software Solutions",
            producer="ReportLab 4.0.7",
            creator="ReportLab 4.0.7",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as e:
        print(f"[warn] make_genuine_invoice_tech failed: {e}")


# ---------------------------------------------------------------------------
# GENUINE 5 — Phiếu thu tiền mặt theo Thông tư 200/2014 (Misa SME)
# ---------------------------------------------------------------------------
def make_genuine_phieu_thu(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)

        _vn(page, 50, 60, "CTCP THƯƠNG MẠI DỊCH VỤ NAM PHƯƠNG", size=11, bold=True)
        _vn(page, 50, 76, "Địa chỉ: 256 Nguyễn Trãi, P.8, Q.5, TP. HCM", size=9)
        _vn(page, 50, 90, "MST: 0312987654", size=9)
        _vn(page, 400, 60, "Mẫu số 01-TT", size=9)
        _vn(page, 400, 76, "(Ban hành theo Thông tư", size=9)
        _vn(page, 400, 90, "200/2014/TT-BTC)", size=9)

        _vn(page, 235, 140, "PHIẾU THU", size=18, bold=True)
        _vn(page, 245, 165, "Ngày 05/12/2025", size=10)
        _vn(page, 380, 165, "Quyển số: 12", size=10)
        _vn(page, 380, 180, "Số: PT-2025-00128", size=10)
        _vn(page, 380, 195, "Nợ TK: 1111", size=10)
        _vn(page, 380, 210, "Có TK: 1311", size=10)

        _draw_line(page, 240)

        _vn(page, 50, 270, "Họ và tên người nộp tiền:  Trần Thị Lan Anh", size=11)
        _vn(page, 50, 295, "Địa chỉ:  CTCP Thương Mại Hoàng Gia - 12 Lê Lợi, Q.1, TP. HCM", size=11)
        _vn(page, 50, 320, "Lý do nộp:  Thanh toán công nợ hoá đơn 00034521 và 00034587", size=11)
        _vn(page, 50, 345, "Số tiền:  85,420,000 VND", size=11, bold=True)
        _vn(page, 50, 370, "Bằng chữ:  Tám mươi lăm triệu bốn trăm hai mươi nghìn đồng chẵn.", size=11)
        _vn(page, 50, 395, "Kèm theo:  02 (hai) hoá đơn GTGT bản gốc.", size=11)

        _draw_line(page, 420)

        _vn(page, 50, 445, "Đã nhận đủ số tiền (viết bằng chữ): Tám mươi lăm triệu bốn trăm hai mươi nghìn đồng.", size=10)

        _vn(page, 60, 540, "Ngày 05 tháng 12 năm 2025", size=10)
        _vn(page, 70, 580, "Giám đốc", size=10, bold=True)
        _vn(page, 220, 580, "Kế toán trưởng", size=10, bold=True)
        _vn(page, 370, 580, "Người nộp tiền", size=10, bold=True)
        _vn(page, 490, 580, "Thủ quỹ", size=10, bold=True)

        _vn(page, 75, 600, "(Ký, họ tên)", size=9)
        _vn(page, 230, 600, "(Ký, họ tên)", size=9)
        _vn(page, 385, 600, "(Ký, họ tên)", size=9)
        _vn(page, 495, 600, "(Ký, họ tên)", size=9)

        _vn(page, 50, 760, "Phiếu thu được lập bởi phần mềm kế toán Misa SME 2024.", size=8)

        creation = datetime(2025, 12, 5, 15, 20, 0)
        _set_metadata(
            doc,
            title="Phieu thu PT-2025-00128",
            author="CTCP Nam Phuong",
            producer="Misa SME 2024",
            creator="Misa SME 2024",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as e:
        print(f"[warn] make_genuine_phieu_thu failed: {e}")


# ---------------------------------------------------------------------------
# GENUINE 6 — Phiếu chi 1 trang (FAST Accounting)
# ---------------------------------------------------------------------------
def make_genuine_phieu_chi(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)

        _vn(page, 50, 60, "CÔNG TY TNHH XÂY DỰNG MINH KHANG", size=11, bold=True)
        _vn(page, 50, 76, "Địa chỉ: 145 Lý Thường Kiệt, P.7, Q. Tân Bình, TP. HCM", size=9)
        _vn(page, 50, 90, "MST: 0315432198", size=9)
        _vn(page, 400, 60, "Mẫu số 02-TT", size=9)
        _vn(page, 400, 76, "(Ban hành theo Thông tư", size=9)
        _vn(page, 400, 90, "200/2014/TT-BTC)", size=9)

        _vn(page, 240, 140, "PHIẾU CHI", size=18, bold=True)
        _vn(page, 245, 165, "Ngày 14/01/2026", size=10)
        _vn(page, 380, 165, "Quyển số: 01", size=10)
        _vn(page, 380, 180, "Số: PC-2026-00018", size=10)
        _vn(page, 380, 195, "Nợ TK: 6428", size=10)
        _vn(page, 380, 210, "Có TK: 1111", size=10)

        _draw_line(page, 240)

        _vn(page, 50, 270, "Họ và tên người nhận tiền:  Phạm Minh Quang", size=11)
        _vn(page, 50, 295, "Địa chỉ:  Phòng Hành chính - Công ty TNHH Xây Dựng Minh Khang", size=11)
        _vn(page, 50, 320, "Lý do chi:  Tạm ứng mua văn phòng phẩm và thiết bị in tháng 1/2026", size=11)
        _vn(page, 50, 345, "Số tiền:  12,500,000 VND", size=11, bold=True)
        _vn(page, 50, 370, "Bằng chữ:  Mười hai triệu năm trăm nghìn đồng chẵn.", size=11)
        _vn(page, 50, 395, "Kèm theo:  01 (một) đề nghị tạm ứng đã duyệt.", size=11)

        _draw_line(page, 420)

        _vn(page, 50, 445, "Đã nhận đủ số tiền (viết bằng chữ): Mười hai triệu năm trăm nghìn đồng.", size=10)

        _vn(page, 60, 540, "Ngày 14 tháng 01 năm 2026", size=10)
        _vn(page, 70, 580, "Giám đốc", size=10, bold=True)
        _vn(page, 220, 580, "Kế toán trưởng", size=10, bold=True)
        _vn(page, 370, 580, "Người nhận tiền", size=10, bold=True)
        _vn(page, 490, 580, "Thủ quỹ", size=10, bold=True)

        _vn(page, 75, 600, "(Ký, họ tên)", size=9)
        _vn(page, 230, 600, "(Ký, họ tên)", size=9)
        _vn(page, 385, 600, "(Ký, họ tên)", size=9)
        _vn(page, 495, 600, "(Ký, họ tên)", size=9)

        _vn(page, 50, 760, "Phiếu chi được lập bởi FAST Accounting 11.", size=8)

        creation = datetime(2026, 1, 14, 11, 5, 0)
        _set_metadata(
            doc,
            title="Phieu chi PC-2026-00018",
            author="Cty TNHH Minh Khang",
            producer="FAST Accounting 11",
            creator="FAST Accounting 11",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as e:
        print(f"[warn] make_genuine_phieu_chi failed: {e}")


# ---------------------------------------------------------------------------
# GENUINE 7 — Hợp đồng kinh tế 2 trang (Microsoft Word for Office 365)
# ---------------------------------------------------------------------------
def make_genuine_hop_dong(path: Path) -> None:
    try:
        doc = fitz.open()

        # ---- Page 1 ----
        page = doc.new_page(width=595, height=842)

        _vn(page, 200, 65, "CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM", size=11, bold=True)
        _vn(page, 230, 82, "Độc lập - Tự do - Hạnh phúc", size=10, bold=True)
        _vn(page, 280, 100, "-----o0o-----", size=10)

        _vn(page, 215, 140, "HỢP ĐỒNG KINH TẾ", size=15, bold=True)
        _vn(page, 200, 162, "Số: 24/2026/HĐKT-AB", size=10)

        _vn(page, 50, 200, "- Căn cứ Bộ luật Dân sự số 91/2015/QH13 ngày 24/11/2015;", size=10)
        _vn(page, 50, 218, "- Căn cứ Luật Thương mại số 36/2005/QH11 ngày 14/06/2005;", size=10)
        _vn(page, 50, 236, "- Căn cứ nhu cầu và khả năng của hai bên,", size=10)

        _vn(page, 50, 270, "Hôm nay, ngày 12 tháng 02 năm 2026, tại TP. Hồ Chí Minh, chúng tôi gồm:", size=10)

        _vn(page, 50, 305, "BÊN A (BÊN MUA): CÔNG TY CỔ PHẦN THỰC PHẨM AN PHÚ", size=11, bold=True)
        _vn(page, 50, 322, "Địa chỉ:  Số 12 Đường Số 7, KCN Tân Bình, P. Tây Thạnh, Q. Tân Phú, TP. HCM", size=10)
        _vn(page, 50, 338, "Mã số thuế:  0312456789", size=10)
        _vn(page, 50, 354, "Đại diện:  Ông Nguyễn Văn An             Chức vụ:  Tổng Giám đốc", size=10)
        _vn(page, 50, 370, "Số TK:  0071000456789 - Vietcombank CN TP. HCM", size=10)

        _vn(page, 50, 405, "BÊN B (BÊN BÁN): CÔNG TY TNHH NÔNG SẢN SẠCH HÀ NỘI", size=11, bold=True)
        _vn(page, 50, 422, "Địa chỉ:  Lô C5, KCN Quang Minh, H. Mê Linh, TP. Hà Nội", size=10)
        _vn(page, 50, 438, "Mã số thuế:  0108765432", size=10)
        _vn(page, 50, 454, "Đại diện:  Bà Trần Thị Lan Anh           Chức vụ:  Giám đốc", size=10)
        _vn(page, 50, 470, "Số TK:  21010008765432 - BIDV CN Hà Nội", size=10)

        _vn(page, 50, 510, "Hai bên thống nhất ký kết hợp đồng với các điều khoản như sau:", size=10)

        _vn(page, 50, 545, "ĐIỀU 1: NỘI DUNG HỢP ĐỒNG", size=11, bold=True)
        _vn(page, 50, 565, "Bên B đồng ý bán và Bên A đồng ý mua các sản phẩm nông sản sạch theo bảng kê", size=10)
        _vn(page, 50, 580, "đính kèm (Phụ lục 01). Tổng giá trị hợp đồng: 1,250,000,000 VND (đã bao gồm VAT).", size=10)

        _vn(page, 50, 615, "ĐIỀU 2: PHƯƠNG THỨC THANH TOÁN", size=11, bold=True)
        _vn(page, 50, 635, "- Tạm ứng 30% giá trị hợp đồng trong vòng 05 ngày sau khi ký kết.", size=10)
        _vn(page, 50, 650, "- Thanh toán 60% sau khi giao hàng và nghiệm thu.", size=10)
        _vn(page, 50, 665, "- Thanh toán 10% còn lại sau 30 ngày kể từ ngày nghiệm thu.", size=10)
        _vn(page, 50, 680, "- Hình thức: Chuyển khoản qua tài khoản đã nêu tại phần thông tin các bên.", size=10)

        _vn(page, 50, 800, "Trang 1/2", size=8)

        # ---- Page 2 ----
        page2 = doc.new_page(width=595, height=842)

        _vn(page2, 50, 70, "ĐIỀU 3: THỜI GIAN VÀ ĐỊA ĐIỂM GIAO HÀNG", size=11, bold=True)
        _vn(page2, 50, 90, "- Thời gian: Từ ngày 01/03/2026 đến hết ngày 30/06/2026, giao theo từng đợt.", size=10)
        _vn(page2, 50, 105, "- Địa điểm: Kho trung tâm của Bên A tại 12 Đường Số 7, KCN Tân Bình, TP. HCM.", size=10)
        _vn(page2, 50, 120, "- Bên B chịu chi phí vận chuyển và bảo hiểm hàng hoá đến địa điểm giao hàng.", size=10)

        _vn(page2, 50, 155, "ĐIỀU 4: CHẤT LƯỢNG HÀNG HOÁ", size=11, bold=True)
        _vn(page2, 50, 175, "Hàng hoá phải đạt tiêu chuẩn VietGAP, có giấy chứng nhận an toàn thực phẩm, ", size=10)
        _vn(page2, 50, 190, "bao bì nguyên vẹn, hạn sử dụng còn tối thiểu 2/3 thời gian kể từ ngày sản xuất.", size=10)

        _vn(page2, 50, 225, "ĐIỀU 5: ĐIỀU KHOẢN PHẠT VI PHẠM", size=11, bold=True)
        _vn(page2, 50, 245, "- Phạt 0.05%/ngày trên giá trị nghĩa vụ chậm thực hiện, tối đa 8% giá trị hợp đồng.", size=10)
        _vn(page2, 50, 260, "- Hàng không đạt chất lượng: Bên B đổi trả 100% trong vòng 48h.", size=10)

        _vn(page2, 50, 295, "ĐIỀU 6: GIẢI QUYẾT TRANH CHẤP", size=11, bold=True)
        _vn(page2, 50, 315, "Hai bên ưu tiên thương lượng. Nếu không đạt thỏa thuận, tranh chấp sẽ được giải", size=10)
        _vn(page2, 50, 330, "quyết tại Trung tâm Trọng tài Quốc tế Việt Nam (VIAC).", size=10)

        _vn(page2, 50, 365, "ĐIỀU 7: HIỆU LỰC HỢP ĐỒNG", size=11, bold=True)
        _vn(page2, 50, 385, "Hợp đồng có hiệu lực kể từ ngày ký, được lập thành 04 bản, mỗi bên giữ 02 bản", size=10)
        _vn(page2, 50, 400, "có giá trị pháp lý như nhau.", size=10)

        _vn(page2, 100, 480, "ĐẠI DIỆN BÊN A", size=11, bold=True)
        _vn(page2, 380, 480, "ĐẠI DIỆN BÊN B", size=11, bold=True)
        _vn(page2, 115, 500, "(Ký, đóng dấu)", size=9)
        _vn(page2, 395, 500, "(Ký, đóng dấu)", size=9)

        _vn(page2, 105, 600, "Nguyễn Văn An", size=10, bold=True)
        _vn(page2, 380, 600, "Trần Thị Lan Anh", size=10, bold=True)
        _vn(page2, 105, 616, "Tổng Giám đốc", size=10)
        _vn(page2, 390, 616, "Giám đốc", size=10)

        _vn(page2, 50, 800, "Trang 2/2", size=8)

        creation = datetime(2026, 2, 12, 16, 40, 0)
        _set_metadata(
            doc,
            title="Hop dong kinh te 24-2026-HDKT-AB",
            author="An Phu Food JSC",
            producer="Microsoft Word for Office 365",
            creator="Microsoft Word for Office 365",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as e:
        print(f"[warn] make_genuine_hop_dong failed: {e}")


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
LABELS_EXTRA: dict[str, str] = {
    "genuine_statement_vcb_full.pdf": "clean",
    "genuine_statement_bidv_short.pdf": "clean",
    "genuine_invoice_food_1.pdf": "clean",
    "genuine_invoice_tech_1.pdf": "clean",
    "genuine_phieu_thu_1.pdf": "clean",
    "genuine_phieu_chi_1.pdf": "clean",
    "genuine_hop_dong_1.pdf": "clean",
}

ALL_GENERATORS: list[tuple[str, callable]] = [
    ("genuine_statement_vcb_full.pdf", make_genuine_statement_vcb_full),
    ("genuine_statement_bidv_short.pdf", make_genuine_statement_bidv_short),
    ("genuine_invoice_food_1.pdf", make_genuine_invoice_food),
    ("genuine_invoice_tech_1.pdf", make_genuine_invoice_tech),
    ("genuine_phieu_thu_1.pdf", make_genuine_phieu_thu),
    ("genuine_phieu_chi_1.pdf", make_genuine_phieu_chi),
    ("genuine_hop_dong_1.pdf", make_genuine_hop_dong),
]


def register(out_dir: Path) -> None:
    """Generate all extension-2 PDFs into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, fn in ALL_GENERATORS:
        try:
            fn(out_dir / filename)
            print(f"[ok] {filename}")
        except Exception as e:
            print(f"[error] {filename}: {e}")
