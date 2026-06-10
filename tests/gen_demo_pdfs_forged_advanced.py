"""Extension Batch 4 — 7 forged Vietnamese PDFs (object + XMP + date techniques).

Each generator targets a specific detector path:
  1. backdated_3_months       -> mod_date_old (HIGH)
  2. xmp_history_3_entries    -> detect_producer_history (xmpMM:History anomalies)
  3. embedded_javascript      -> detect_object_anomalies (/JS present)
  4. embedded_file_attachment -> detect_object_anomalies (/EmbeddedFile present)
  5. modified_after_creation  -> mod_after_creation (MEDIUM)
  6. no_metadata_at_all       -> missing_producer
  7. overlapping_text         -> detect_text_anomalies text_overlap

All generators are wrapped in try/except so a failure in one does not
abort the whole batch run.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import fitz  # PyMuPDF

from tests.gen_demo_pdfs import _pdf_date, _set_metadata, _draw_line, _vn


# ---------------------------------------------------------------------------
# Small reusable layout helpers — keep each PDF visually plausible so the
# pixel/layout extractor has real Vietnamese content to chew on.
# ---------------------------------------------------------------------------
def _draw_unc_skeleton(
    page: fitz.Page,
    *,
    bank_line: str,
    branch_line: str,
    unc_no: str,
    date_str: str,
    sender_name: str,
    sender_account: str,
    sender_bank: str,
    recipient_name: str,
    recipient_account: str,
    recipient_bank: str,
    amount_figures: str,
    amount_words: str,
    description: str,
) -> None:
    _vn(page, 50, 60, bank_line, size=11, bold=True)
    _vn(page, 50, 75, branch_line, size=9)

    _vn(page, 175, 130, "ỦY NHIỆM CHI / PAYMENT ORDER", size=15, bold=True)
    _vn(page, 250, 150, f"Số: {unc_no}", size=10)
    _vn(page, 245, 165, f"Ngày / Date: {date_str}", size=10)

    _draw_line(page, 195)
    _vn(page, 50, 215, "NGƯỜI CHUYỂN / SENDER", size=11, bold=True)
    _vn(page, 50, 235, f"Tên / Name: {sender_name}", size=10)
    _vn(page, 50, 250, f"Số tài khoản / Account No: {sender_account}", size=10)
    _vn(page, 50, 265, f"Tại ngân hàng: {sender_bank}", size=10)

    _draw_line(page, 285)
    _vn(page, 50, 305, "NGƯỜI HƯỞNG / RECIPIENT", size=11, bold=True)
    _vn(page, 50, 325, f"Tên / Name: {recipient_name}", size=10)
    _vn(page, 50, 340, f"Số tài khoản / Account No: {recipient_account}", size=10)
    _vn(page, 50, 355, f"Tại ngân hàng: {recipient_bank}", size=10)

    _draw_line(page, 375)
    _vn(page, 50, 395, "SỐ TIỀN / AMOUNT", size=11, bold=True)
    _vn(page, 50, 415, f"Bằng số / In figures: {amount_figures}", size=11)
    _vn(page, 50, 432, f"Bằng chữ / In words: {amount_words}", size=10)

    _vn(page, 50, 465, f"Nội dung / Description: {description}", size=10)

    _vn(page, 80, 700, "Người lập", size=10)
    _vn(page, 280, 700, "Kế toán trưởng", size=10)
    _vn(page, 460, 700, "Chủ tài khoản", size=10)
    _vn(page, 90, 750, "(Ký, họ tên)", size=9)
    _vn(page, 290, 750, "(Ký, họ tên)", size=9)
    _vn(page, 465, 750, "(Ký, đóng dấu)", size=9)


def _draw_invoice_skeleton(
    page: fitz.Page,
    *,
    company_name: str,
    company_address: str,
    company_mst: str,
    invoice_no: str,
    invoice_date: str,
    customer_name: str,
    customer_address: str,
    rows: list[tuple[str, str, str, str, str]],
    subtotal: str,
    vat: str,
    total: str,
    total_words: str,
) -> None:
    _vn(page, 50, 60, company_name, size=14, bold=True)
    _vn(page, 50, 78, f"Địa chỉ: {company_address}", size=9)
    _vn(page, 50, 92, f"MST: {company_mst}", size=9)

    _vn(page, 180, 130, "HÓA ĐƠN GIÁ TRỊ GIA TĂNG", size=15, bold=True)
    _vn(page, 245, 150, "(VAT INVOICE)", size=9)

    _vn(page, 50, 185, f"Số hóa đơn / Invoice No: {invoice_no}", size=10)
    _vn(page, 50, 200, f"Ngày / Date: {invoice_date}", size=10)

    _vn(page, 50, 235, f"Khách hàng / Customer: {customer_name}", size=10)
    _vn(page, 50, 250, f"Địa chỉ: {customer_address}", size=10)

    _draw_line(page, 280)
    _vn(page, 55, 295, "STT", size=10, bold=True)
    _vn(page, 100, 295, "Mô tả hàng hoá, dịch vụ", size=10, bold=True)
    _vn(page, 330, 295, "SL", size=10, bold=True)
    _vn(page, 380, 295, "Đơn giá", size=10, bold=True)
    _vn(page, 470, 295, "Thành tiền", size=10, bold=True)
    _draw_line(page, 305)

    y = 325
    for r in rows:
        _vn(page, 55, y, r[0])
        _vn(page, 100, y, r[1])
        _vn(page, 330, y, r[2])
        _vn(page, 380, y, r[3])
        _vn(page, 470, y, r[4])
        y += 18
    _draw_line(page, y + 2)

    _vn(page, 380, y + 25, "Cộng tiền hàng:", size=10)
    _vn(page, 470, y + 25, subtotal, size=10)
    _vn(page, 380, y + 42, "Thuế GTGT (10%):", size=10)
    _vn(page, 470, y + 42, vat, size=10)
    _vn(page, 380, y + 60, "Tổng cộng:", size=11, bold=True)
    _vn(page, 470, y + 60, total, size=11, bold=True)

    _vn(page, 50, y + 100, f"Bằng chữ: {total_words}", size=10)

    _vn(page, 80, 760, "Người mua hàng", size=10)
    _vn(page, 380, 760, "Người bán hàng", size=10)
    _vn(page, 95, 800, "(Ký, họ tên)", size=9)
    _vn(page, 395, 800, "(Ký, họ tên)", size=9)


# ===========================================================================
# 1. FORGED — backdated 3 months
#    CreationDate = 2026-04-01 but ModDate = 2026-01-01 (impossible: edit
#    happened months BEFORE creation). detect_producer_history flags this
#    as mod_date_old (HIGH severity).
# ===========================================================================
def make_forged_backdated_3_months(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _draw_unc_skeleton(
            page,
            bank_line="NGÂN HÀNG TMCP KỸ THƯƠNG VIỆT NAM (TECHCOMBANK)",
            branch_line="Chi nhánh: TP. Hồ Chí Minh",
            unc_no="UNC202604010123",
            date_str="01/04/2026",
            sender_name="CÔNG TY TNHH XÂY DỰNG HOÀNG GIA",
            sender_account="19036521478001",
            sender_bank="Techcombank - CN Tân Bình",
            recipient_name="CTCP VẬT LIỆU XÂY DỰNG MIỀN NAM",
            recipient_account="0451000789456",
            recipient_bank="Vietcombank - CN Bình Thạnh",
            amount_figures="85,000,000 VND",
            amount_words="Tám mươi lăm triệu đồng chẵn.",
            description="Thanh toán hợp đồng cung ứng vật liệu HĐ-2026-118",
        )

        creation = datetime(2026, 4, 1, 9, 0, 0)
        # ModDate 3 months BEFORE creation — broken timeline.
        mod = datetime(2026, 1, 1, 9, 0, 0)
        _set_metadata(
            doc,
            title="UNC202604010123",
            author="Techcombank Internet Banking",
            producer="Techcombank Internet Banking",
            creator="Techcombank Internet Banking",
            creation=creation,
            mod=mod,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[batch4] make_forged_backdated_3_months failed: {exc}")


# ===========================================================================
# 2. FORGED — XMP metadata with xmpMM:History (3 entries, mixed producers)
#    We save the PDF first, then inject a fully-formed XMP packet referenced
#    from /Catalog /Metadata. detect_producer_history will see multiple
#    History entries with diverging producer/parameter strings.
# ===========================================================================
def make_forged_xmp_history_3_entries(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _draw_invoice_skeleton(
            page,
            company_name="CÔNG TY TNHH THỰC PHẨM HỮU CƠ VIỆT NAM",
            company_address="Số 88 Đường Cộng Hòa, P.13, Q. Tân Bình, TP. HCM",
            company_mst="0314556789",
            invoice_no="TPHC-2026-0457",
            invoice_date="22/03/2026",
            customer_name="Siêu thị BÁCH HÓA XANH",
            customer_address="123 Nguyễn Văn Linh, Q.7, TP.HCM",
            rows=[
                ("1", "Gạo ST25 Sóc Trăng 5kg", "200", "180,000", "36,000,000"),
                ("2", "Dầu ăn Tường An 5L", "100", "210,000", "21,000,000"),
                ("3", "Nước mắm Phú Quốc 750ml", "150", "85,000", "12,750,000"),
            ],
            subtotal="69,750,000",
            vat="6,975,000",
            total="76,725,000",
            total_words="Bảy mươi sáu triệu bảy trăm hai mươi lăm nghìn đồng chẵn.",
        )

        creation = datetime(2026, 3, 22, 10, 15, 0)
        _set_metadata(
            doc,
            title="Hoá đơn TPHC-2026-0457",
            author="CTY TPHC Viet Nam",
            producer="iText 7.2.0",
            creator="iText 7.2.0",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()

        # Now build a custom XMP packet with xmpMM:History (3 entries with
        # different producers) and attach it as the /Catalog /Metadata stream.
        xmp_packet = (
            "<?xpacket begin=\"\xef\xbb\xbf\" id=\"W5M0MpCehiHzreSzNTczkc9d\"?>\n"
            "<x:xmpmeta xmlns:x=\"adobe:ns:meta/\">\n"
            "  <rdf:RDF xmlns:rdf=\"http://www.w3.org/1999/02/22-rdf-syntax-ns#\">\n"
            "    <rdf:Description rdf:about=\"\"\n"
            "        xmlns:xmp=\"http://ns.adobe.com/xap/1.0/\"\n"
            "        xmlns:xmpMM=\"http://ns.adobe.com/xap/1.0/mm/\"\n"
            "        xmlns:stEvt=\"http://ns.adobe.com/xap/1.0/sType/ResourceEvent#\"\n"
            "        xmlns:pdf=\"http://ns.adobe.com/pdf/1.3/\">\n"
            "      <xmp:CreatorTool>iText 7.2.0</xmp:CreatorTool>\n"
            "      <pdf:Producer>iText 7.2.0</pdf:Producer>\n"
            "      <xmpMM:History>\n"
            "        <rdf:Seq>\n"
            "          <rdf:li rdf:parseType=\"Resource\">\n"
            "            <stEvt:action>created</stEvt:action>\n"
            "            <stEvt:softwareAgent>iText 7.2.0</stEvt:softwareAgent>\n"
            "            <stEvt:when>2026-03-22T10:15:00+07:00</stEvt:when>\n"
            "            <stEvt:parameters>created from template</stEvt:parameters>\n"
            "          </rdf:li>\n"
            "          <rdf:li rdf:parseType=\"Resource\">\n"
            "            <stEvt:action>converted</stEvt:action>\n"
            "            <stEvt:softwareAgent>Foxit PhantomPDF 11.2.1</stEvt:softwareAgent>\n"
            "            <stEvt:when>2026-03-23T14:42:11+07:00</stEvt:when>\n"
            "            <stEvt:parameters>parameters changed</stEvt:parameters>\n"
            "          </rdf:li>\n"
            "          <rdf:li rdf:parseType=\"Resource\">\n"
            "            <stEvt:action>saved</stEvt:action>\n"
            "            <stEvt:softwareAgent>Adobe Acrobat Pro DC 2023</stEvt:softwareAgent>\n"
            "            <stEvt:when>2026-03-25T09:08:55+07:00</stEvt:when>\n"
            "            <stEvt:parameters>parameters changed by editor</stEvt:parameters>\n"
            "          </rdf:li>\n"
            "        </rdf:Seq>\n"
            "      </xmpMM:History>\n"
            "    </rdf:Description>\n"
            "  </rdf:RDF>\n"
            "</x:xmpmeta>\n"
            "<?xpacket end=\"w\"?>"
        ).encode("utf-8")

        # Re-open, attach XMP as an indirect object, and patch /Catalog.
        doc2 = fitz.open(path)
        new_xref = doc2.get_new_xref()
        doc2.update_object(
            new_xref,
            f"<</Type/Metadata/Subtype/XML/Length {len(xmp_packet)}>>",
        )
        doc2.update_stream(new_xref, xmp_packet)

        catalog_xref = doc2.pdf_catalog()
        catalog_src = doc2.xref_object(catalog_xref, compressed=False)
        if "/Metadata" in catalog_src:
            # Replace any existing /Metadata reference with our new one.
            import re as _re
            patched = _re.sub(
                r"/Metadata\s+\d+\s+\d+\s+R",
                f"/Metadata {new_xref} 0 R",
                catalog_src,
            )
        else:
            patched = catalog_src.replace(">>", f"/Metadata {new_xref} 0 R>>", 1)
        doc2.update_object(catalog_xref, patched)
        doc2.saveIncr()
        doc2.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[batch4] make_forged_xmp_history_3_entries failed: {exc}")


# ===========================================================================
# 3. FORGED — embedded JavaScript action
#    Inject a JavaScript object and reference it via /OpenAction in the
#    catalog. detect_object_anomalies will see "/JS" in the document
#    structure (HIGH severity for a bank/invoice PDF).
# ===========================================================================
def make_forged_embedded_javascript(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _draw_unc_skeleton(
            page,
            bank_line="NGÂN HÀNG TMCP QUÂN ĐỘI (MBBANK)",
            branch_line="Chi nhánh: Hà Nội",
            unc_no="UNC202605200077",
            date_str="20/05/2026",
            sender_name="CTCP CÔNG NGHỆ ĐỈNH CAO",
            sender_account="0123456789012",
            sender_bank="MBBank - CN Ba Đình",
            recipient_name="CÔNG TY TNHH DỊCH VỤ KẾ TOÁN AN PHÚ",
            recipient_account="9876543210987",
            recipient_bank="BIDV - CN Đống Đa",
            amount_figures="42,500,000 VND",
            amount_words="Bốn mươi hai triệu năm trăm nghìn đồng chẵn.",
            description="Thanh toán phí dịch vụ kế toán quý 2/2026",
        )

        creation = datetime(2026, 5, 20, 11, 30, 0)
        _set_metadata(
            doc,
            title="UNC202605200077",
            author="MBBank Internet Banking",
            producer="MBBank Internet Banking",
            creator="MBBank Internet Banking",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()

        # Re-open: add a JS action object + reference it from /Catalog /OpenAction.
        doc2 = fitz.open(path)
        js_xref = doc2.get_new_xref()
        js_body = (
            "<</Type/Action/S/JavaScript"
            "/JS(app.alert('Document loaded — please verify your account.');)>>"
        )
        doc2.update_object(js_xref, js_body)

        catalog_xref = doc2.pdf_catalog()
        catalog_src = doc2.xref_object(catalog_xref, compressed=False)
        if "/OpenAction" in catalog_src:
            import re as _re
            patched = _re.sub(
                r"/OpenAction\s+\d+\s+\d+\s+R",
                f"/OpenAction {js_xref} 0 R",
                catalog_src,
            )
        else:
            patched = catalog_src.replace(">>", f"/OpenAction {js_xref} 0 R>>", 1)
        doc2.update_object(catalog_xref, patched)
        doc2.saveIncr()
        doc2.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[batch4] make_forged_embedded_javascript failed: {exc}")


# ===========================================================================
# 4. FORGED — embedded file attachment
#    Use embfile_add to attach a small payload; the resulting PDF carries
#    an /EmbeddedFile entry which detect_object_anomalies flags.
# ===========================================================================
def make_forged_embedded_file_attachment(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _draw_invoice_skeleton(
            page,
            company_name="CÔNG TY CỔ PHẦN THƯƠNG MẠI SAO VIỆT",
            company_address="Số 12 Nguyễn Trãi, P. Bến Thành, Q.1, TP. HCM",
            company_mst="0307891234",
            invoice_no="SVN-2026-0218",
            invoice_date="18/04/2026",
            customer_name="CÔNG TY TNHH GIÁO DỤC ÁNH SAO",
            customer_address="56 Lý Thường Kiệt, Q. Tân Bình, TP. HCM",
            rows=[
                ("1", "Máy chiếu Epson EB-X06", "5", "12,500,000", "62,500,000"),
                ("2", "Bảng tương tác 75 inch", "2", "28,000,000", "56,000,000"),
                ("3", "Cáp HDMI 4K 5m", "10", "350,000", "3,500,000"),
            ],
            subtotal="122,000,000",
            vat="12,200,000",
            total="134,200,000",
            total_words="Một trăm ba mươi bốn triệu hai trăm nghìn đồng chẵn.",
        )

        creation = datetime(2026, 4, 18, 14, 0, 0)
        _set_metadata(
            doc,
            title="Hoá đơn SVN-2026-0218",
            author="Sao Viet Trading",
            producer="iTextSharp 5.5.13",
            creator="iTextSharp 5.5.13",
            creation=creation,
        )

        # Embed a small "supporting" file — PyMuPDF will add /EmbeddedFile.
        attachment_bytes = (
            "Phu luc hop dong HD-SVN-2026-0218\n"
            "Ngay: 18/04/2026\n"
            "Noi dung: Cam ket bao hanh 24 thang cho toan bo thiet bi.\n"
        ).encode("utf-8")
        try:
            doc.embfile_add(
                "phu_luc_hop_dong.txt",
                attachment_bytes,
                filename="phu_luc_hop_dong.txt",
                desc="Phụ lục hợp đồng đính kèm",
            )
        except Exception:
            # Older PyMuPDF signatures
            doc.embfile_add("phu_luc_hop_dong.txt", attachment_bytes)

        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[batch4] make_forged_embedded_file_attachment failed: {exc}")


# ===========================================================================
# 5. FORGED — ModDate = CreationDate + 60 days
#    Producer still legit, but the file was modified two months after
#    creation — detect_producer_history flags mod_after_creation (MEDIUM).
# ===========================================================================
def make_forged_modified_after_creation(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _draw_unc_skeleton(
            page,
            bank_line="NGÂN HÀNG TMCP ĐẦU TƯ VÀ PHÁT TRIỂN VIỆT NAM (BIDV)",
            branch_line="Chi nhánh: Hà Nội",
            unc_no="UNC202602100345",
            date_str="10/02/2026",
            sender_name="CTCP THỰC PHẨM HẢI SẢN ĐẠI DƯƠNG",
            sender_account="21010001234567",
            sender_bank="BIDV - CN Cầu Giấy",
            recipient_name="CÔNG TY TNHH BAO BÌ XANH",
            recipient_account="0571000456789",
            recipient_bank="Sacombank - CN Hà Đông",
            amount_figures="28,750,000 VND",
            amount_words="Hai mươi tám triệu bảy trăm năm mươi nghìn đồng chẵn.",
            description="Thanh toán đơn hàng bao bì tháng 02/2026",
        )

        creation = datetime(2026, 2, 10, 9, 45, 0)
        mod = creation + timedelta(days=60)  # 60 days later
        _set_metadata(
            doc,
            title="UNC202602100345",
            author="BIDV iBank",
            producer="BIDV iBank Export Service 3.1",
            creator="BIDV iBank Export Service 3.1",
            creation=creation,
            mod=mod,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[batch4] make_forged_modified_after_creation failed: {exc}")


# ===========================================================================
# 6. FORGED — no metadata at all (producer/creator/dates blank)
#    Legit-looking UNC layout but missing every metadata field. The
#    detect_metadata pass will flag missing_producer; for a bank document
#    this is highly suspicious.
# ===========================================================================
def make_forged_no_metadata_at_all(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _draw_unc_skeleton(
            page,
            bank_line="NGÂN HÀNG TMCP Á CHÂU (ACB)",
            branch_line="Chi nhánh: TP. Hồ Chí Minh",
            unc_no="UNC202603150812",
            date_str="15/03/2026",
            sender_name="CÔNG TY TNHH MỘT THÀNH VIÊN PHÚ THỊNH",
            sender_account="0987654321098",
            sender_bank="ACB - CN Quận 5",
            recipient_name="CTCP XUẤT NHẬP KHẨU MIỀN TRUNG",
            recipient_account="1122334455667",
            recipient_bank="OCB - CN Đà Nẵng",
            amount_figures="156,800,000 VND",
            amount_words="Một trăm năm mươi sáu triệu tám trăm nghìn đồng chẵn.",
            description="Thanh toán lô hàng xuất khẩu HĐ-XK-2026-052",
        )

        # Wipe every metadata field.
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
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[batch4] make_forged_no_metadata_at_all failed: {exc}")


# ===========================================================================
# 7. FORGED — overlapping currency amount text
#    Insert the original "50,000,000" then stamp "5,000,000" on top at the
#    same coordinates without redacting. detect_text_anomalies will pick
#    up the overlapping spans on the total line.
# ===========================================================================
def make_forged_overlapping_text(path: Path) -> None:
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        _draw_invoice_skeleton(
            page,
            company_name="CÔNG TY TNHH KỸ THUẬT SỐ FUTURE TECH",
            company_address="Số 245 Trường Chinh, Q. Tân Bình, TP. HCM",
            company_mst="0316778899",
            invoice_no="FT-2026-1102",
            invoice_date="02/05/2026",
            customer_name="CTCP TRUYỀN THÔNG MEDIA STAR",
            customer_address="78 Nguyễn Đình Chiểu, Q.3, TP. HCM",
            rows=[
                ("1", "Máy chủ Dell PowerEdge R750", "1", "45,000,000", "45,000,000"),
                ("2", "Tủ rack mạng 42U", "1", "5,000,000", "5,000,000"),
            ],
            subtotal="50,000,000",
            vat="5,000,000",
            total="55,000,000",
            total_words="Năm mươi lăm triệu đồng chẵn.",
        )

        # Now stamp a competing amount over the printed total figures.
        # We intentionally do NOT draw a white rectangle first — so both
        # text spans coexist at near-identical coordinates, which is what
        # the text-overlap detector hunts for.
        overlap_y = 325 + 2 * 18 + 25  # matches subtotal y in skeleton
        _vn(page, 470, overlap_y, "5,000,000", size=10)  # ghost overlay
        # Second overlap on the total line
        total_y = 325 + 2 * 18 + 60
        _vn(page, 470, total_y, "5,500,000", size=11, bold=True)

        creation = datetime(2026, 5, 2, 16, 20, 0)
        _set_metadata(
            doc,
            title="Hoá đơn FT-2026-1102",
            author="Future Tech",
            producer="ReportLab 4.0.7",
            creator="ReportLab 4.0.7",
            creation=creation,
        )
        doc.save(path, deflate=True)
        doc.close()
    except Exception as exc:  # noqa: BLE001
        print(f"[batch4] make_forged_overlapping_text failed: {exc}")


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
LABELS_EXTRA: dict[str, str] = {
    "forged_backdated_3_months.pdf": "high_risk",
    "forged_xmp_history_3_entries.pdf": "high_risk",
    "forged_embedded_javascript.pdf": "high_risk",
    "forged_embedded_file_attachment.pdf": "high_risk",
    "forged_modified_after_creation.pdf": "high_risk",
    "forged_no_metadata_at_all.pdf": "high_risk",
    "forged_overlapping_text.pdf": "high_risk",
}

ALL_GENERATORS: list[tuple[str, callable]] = [
    ("forged_backdated_3_months.pdf", make_forged_backdated_3_months),
    ("forged_xmp_history_3_entries.pdf", make_forged_xmp_history_3_entries),
    ("forged_embedded_javascript.pdf", make_forged_embedded_javascript),
    ("forged_embedded_file_attachment.pdf", make_forged_embedded_file_attachment),
    ("forged_modified_after_creation.pdf", make_forged_modified_after_creation),
    ("forged_no_metadata_at_all.pdf", make_forged_no_metadata_at_all),
    ("forged_overlapping_text.pdf", make_forged_overlapping_text),
]


def register(out_dir: Path) -> dict[str, str]:
    """Run every generator in this batch into out_dir.

    Returns LABELS_EXTRA so the caller can merge it into the master LABELS
    dict used by test_pipeline.py.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    for fname, gen in ALL_GENERATORS:
        target = out_dir / fname
        try:
            gen(target)
        except Exception as exc:  # noqa: BLE001 — keep batch going on failures
            print(f"[batch4] {fname} generator raised: {exc}")
    return dict(LABELS_EXTRA)
