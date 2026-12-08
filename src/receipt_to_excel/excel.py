"""把處理結果寫成 Excel：一張彙總表、一張明細表。"""

from __future__ import annotations

from datetime import date, datetime
from typing import IO, Literal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .models import ExtractionResult

Language = Literal["zh", "en"]

_TEXT = {
    "zh": {
        "summary": "單據彙總",
        "items": "明細",
        "summary_headers": [
            "檔名",
            "狀態",
            "單據類型",
            "店家",
            "統一編號",
            "單據號碼",
            "日期",
            "幣別",
            "未稅金額",
            "稅額",
            "總金額",
            "明細筆數",
            "待核對事項",
        ],
        "item_headers": ["檔名", "店家", "日期", "品名", "數量", "單價", "金額"],
        "status": {"ok": "成功", "needs_review": "需核對", "failed": "失敗"},
    },
    "en": {
        "summary": "Summary",
        "items": "Line items",
        "summary_headers": [
            "File",
            "Status",
            "Document type",
            "Vendor",
            "Tax ID",
            "Document no.",
            "Date",
            "Currency",
            "Subtotal",
            "Tax",
            "Total",
            "Line items",
            "Notes",
        ],
        "item_headers": ["File", "Vendor", "Date", "Description", "Qty", "Unit price", "Amount"],
        "status": {"ok": "OK", "needs_review": "Needs review", "failed": "Failed"},
    },
}

_FILLS = {
    "ok": PatternFill("solid", fgColor="FFE8F5E9"),
    "needs_review": PatternFill("solid", fgColor="FFFFF3CD"),
    "failed": PatternFill("solid", fgColor="FFF8D7DA"),
}
_HEADER_FILL = PatternFill("solid", fgColor="FF305496")
_HEADER_FONT = Font(bold=True, color="FFFFFFFF")
_NUMBER_FORMAT = "#,##0.##"
_DATE_FORMAT = "yyyy-mm-dd"


def write_workbook(
    results: list[ExtractionResult], target: str | IO[bytes], *, language: Language = "zh"
) -> None:
    text = _TEXT[language]
    wb = Workbook()
    summary = wb.active
    summary.title = text["summary"]
    items = wb.create_sheet(text["items"])

    _write_header(summary, text["summary_headers"])
    _write_header(items, text["item_headers"])

    for result in results:
        r = result.receipt
        notes = result.error if result.error is not None else "\n".join(result.warnings)
        row = [
            result.source_name,
            text["status"][result.status],
            r.document_type if r else None,
            r.vendor_name if r else None,
            r.vendor_tax_id if r else None,
            r.document_number if r else None,
            _as_date(r.issue_date) if r else None,
            r.currency if r else None,
            r.subtotal if r else None,
            r.tax if r else None,
            r.total if r else None,
            len(r.items) if r else None,
            notes or None,
        ]
        summary.append(row)
        _style_row(summary, summary.max_row, numeric_cols=(9, 10, 11), date_col=7)
        fill = _FILLS[result.status]
        for cell in summary[summary.max_row]:
            cell.fill = fill
        summary.cell(row=summary.max_row, column=13).alignment = Alignment(wrap_text=True)

        if r is None:
            continue
        for item in r.items:
            items.append(
                [
                    result.source_name,
                    r.vendor_name,
                    _as_date(r.issue_date),
                    item.description,
                    item.quantity,
                    item.unit_price,
                    item.amount,
                ]
            )
            _style_row(items, items.max_row, numeric_cols=(5, 6, 7), date_col=3)

    for ws, widths in (
        (summary, [22, 10, 12, 24, 12, 16, 12, 8, 12, 10, 12, 10, 48]),
        (items, [22, 24, 12, 32, 8, 12, 12]),
    ):
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for index, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(index)].width = width

    wb.save(target)


def _write_header(ws: Worksheet, headers: list[str]) -> None:
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT


def _style_row(ws: Worksheet, row: int, *, numeric_cols: tuple[int, ...], date_col: int) -> None:
    for col in numeric_cols:
        ws.cell(row=row, column=col).number_format = _NUMBER_FORMAT
    ws.cell(row=row, column=date_col).number_format = _DATE_FORMAT


def _as_date(value: str | None) -> datetime | str | None:
    """能解析的日期存成 Excel 日期（可排序、篩選）；解析不了就保留原文給人看。"""
    if value is None:
        return None
    try:
        d = date.fromisoformat(value)
    except ValueError:
        return value
    return datetime(d.year, d.month, d.day)
