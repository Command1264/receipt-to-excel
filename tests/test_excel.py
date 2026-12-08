from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from receipt_to_excel.excel import write_workbook
from receipt_to_excel.models import ExtractionResult, LineItem, Receipt


def sample_results() -> list[ExtractionResult]:
    ok = ExtractionResult(
        source_name="bento.png",
        receipt=Receipt(
            document_type="收據",
            vendor_name="好味道便當店",
            vendor_tax_id=None,
            document_number=None,
            issue_date="2026-11-20",
            currency="TWD",
            subtotal=None,
            tax=None,
            total=230,
            items=[
                LineItem(description="雞腿便當", quantity=2, unit_price=100, amount=200),
                LineItem(description="紅茶", quantity=1, unit_price=30, amount=30),
            ],
        ),
    )
    review = ExtractionResult(
        source_name="invoice.pdf",
        receipt=Receipt(
            document_type="invoice",
            vendor_name="Acme Ltd",
            vendor_tax_id=None,
            document_number="INV-001",
            issue_date="not a date",
            currency="USD",
            subtotal=100,
            tax=5,
            total=105,
            items=[LineItem(description="Consulting", quantity=1, unit_price=100, amount=100)],
        ),
        warnings=["日期無法辨識：not a date"],
    )
    failed = ExtractionResult(source_name="broken.gif", error="不支援的檔案類型")
    return [ok, review, failed]


def load(results, language="zh"):
    buffer = BytesIO()
    write_workbook(results, buffer, language=language)
    buffer.seek(0)
    return load_workbook(buffer)


def test_summary_sheet_has_one_row_per_file():
    wb = load(sample_results())
    ws = wb["單據彙總"]
    assert ws.max_row == 4  # 標題列 + 3 個檔案
    headers = [c.value for c in ws[1]]
    assert headers[0] == "檔名"
    assert "總金額" in headers and "待核對事項" in headers


def test_summary_values_and_types():
    ws = load(sample_results())["單據彙總"]
    headers = [c.value for c in ws[1]]
    row = {h: c.value for h, c in zip(headers, ws[2], strict=True)}
    assert row["檔名"] == "bento.png"
    assert row["狀態"] == "成功"
    assert row["店家"] == "好味道便當店"
    assert row["日期"].date() == date(2026, 11, 20)
    assert row["總金額"] == 230
    assert row["明細筆數"] == 2


def test_unparseable_date_is_kept_as_text_and_status_needs_review():
    ws = load(sample_results())["單據彙總"]
    headers = [c.value for c in ws[1]]
    row = {h: c.value for h, c in zip(headers, ws[3], strict=True)}
    assert row["日期"] == "not a date"
    assert row["狀態"] == "需核對"
    assert "日期無法辨識" in row["待核對事項"]


def test_failed_file_shows_error():
    ws = load(sample_results())["單據彙總"]
    headers = [c.value for c in ws[1]]
    row = {h: c.value for h, c in zip(headers, ws[4], strict=True)}
    assert row["狀態"] == "失敗"
    assert row["待核對事項"] == "不支援的檔案類型"


def test_rows_needing_attention_are_highlighted():
    ws = load(sample_results())["單據彙總"]
    ok_fill = ws.cell(row=2, column=1).fill.fgColor.rgb
    review_fill = ws.cell(row=3, column=1).fill.fgColor.rgb
    failed_fill = ws.cell(row=4, column=1).fill.fgColor.rgb
    assert len({ok_fill, review_fill, failed_fill}) == 3


def test_items_sheet_lists_every_line_item_with_source():
    ws = load(sample_results())["明細"]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    assert len(rows) == 3
    assert rows[0][0] == "bento.png"
    assert rows[2][0] == "invoice.pdf"
    assert "Consulting" in rows[2]


def test_header_freeze_and_filter():
    ws = load(sample_results())["單據彙總"]
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref is not None


def test_english_headers():
    wb = load(sample_results(), language="en")
    assert wb.sheetnames == ["Summary", "Line items"]
    assert wb["Summary"]["A1"].value == "File"
    assert wb["Summary"]["B3"].value == "Needs review"
