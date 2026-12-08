"""擷取結果的合理性檢查。

AI 讀單據會出錯，所以每張單據都用規則交叉核對，把可疑處列成「待核對事項」，
讓使用者只需要檢查被標記的列。
"""

from __future__ import annotations

import re
from datetime import date

from .models import Receipt

# 新台幣通常是整數，其他幣別到小數 2 位；0.5 的容許值涵蓋四捨五入差異。
AMOUNT_TOLERANCE = 0.5
_TAX_ID_WEIGHTS = (1, 2, 1, 2, 1, 2, 4, 1)
_UNIFORM_INVOICE_NUMBER = re.compile(r"^[A-Z]{2}-?\d{8}$")


def is_valid_tw_tax_id(value: str) -> bool:
    """依財政部統一編號檢查碼規則（可被 5 整除，2023 年起適用）判斷。"""
    if not re.fullmatch(r"\d{8}", value):
        return False
    total = 0
    for digit, weight in zip(value, _TAX_ID_WEIGHTS, strict=True):
        product = int(digit) * weight
        total += product // 10 + product % 10
    if total % 5 == 0:
        return True
    # 第 7 碼為 7 時乘積 28 的位數和 10 可再算成 1 或 0，等同總和加 1 或不變。
    return value[6] == "7" and (total + 1) % 5 == 0


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= AMOUNT_TOLERANCE


def _fmt(value: float) -> str:
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def check_receipt(receipt: Receipt, *, today: date | None = None) -> list[str]:
    today = today or date.today()
    warnings: list[str] = []

    if receipt.total is None:
        warnings.append("找不到總金額")

    for item in receipt.items:
        if None not in (item.quantity, item.unit_price, item.amount):
            expected = item.quantity * item.unit_price
            if not _close(expected, item.amount):
                warnings.append(
                    f"明細「{item.description}」數量×單價 {_fmt(expected)} "
                    f"與金額 {_fmt(item.amount)} 不符"
                )

    item_amounts = [i.amount for i in receipt.items]
    if item_amounts and None not in item_amounts:
        items_sum = sum(item_amounts)
        if receipt.subtotal is not None:
            target, label = receipt.subtotal, "未稅金額"
        elif receipt.tax is None and receipt.total is not None:
            target, label = receipt.total, "總金額"
        else:
            target = None
        if target is not None and not _close(items_sum, target):
            warnings.append(f"明細加總 {_fmt(items_sum)} 與{label} {_fmt(target)} 不符")

    if None not in (receipt.subtotal, receipt.tax, receipt.total):
        if not _close(receipt.subtotal + receipt.tax, receipt.total):
            warnings.append(
                f"未稅金額＋稅額 {_fmt(receipt.subtotal + receipt.tax)} "
                f"與總金額 {_fmt(receipt.total)} 不符"
            )

    if receipt.issue_date is None:
        warnings.append("找不到日期")
    else:
        try:
            issued = date.fromisoformat(receipt.issue_date)
        except ValueError:
            warnings.append(f"日期無法辨識：{receipt.issue_date}")
        else:
            if issued > today:
                warnings.append(f"日期 {receipt.issue_date} 在未來")
            elif issued.year < 1990:
                warnings.append(f"日期 {receipt.issue_date} 過早，可能是民國年沒有換算")

    if receipt.vendor_tax_id and not is_valid_tw_tax_id(receipt.vendor_tax_id):
        warnings.append(f"統一編號 {receipt.vendor_tax_id} 檢查碼不正確")

    if "統一發票" in receipt.document_type and receipt.document_number:
        if not _UNIFORM_INVOICE_NUMBER.match(receipt.document_number):
            warnings.append(
                f"發票號碼 {receipt.document_number} 格式不符（應為 2 碼英文＋8 碼數字）"
            )

    return warnings
