from datetime import date

from receipt_to_excel.models import LineItem, Receipt
from receipt_to_excel.validation import check_receipt, is_valid_tw_tax_id


def make_receipt(**overrides) -> Receipt:
    base = {
        "document_type": "收據",
        "vendor_name": "好味道便當店",
        "vendor_tax_id": None,
        "document_number": None,
        "issue_date": "2026-11-20",
        "currency": "TWD",
        "subtotal": None,
        "tax": None,
        "total": 230,
        "items": [
            LineItem(description="雞腿便當", quantity=2, unit_price=100, amount=200),
            LineItem(description="紅茶", quantity=1, unit_price=30, amount=30),
        ],
    }
    base.update(overrides)
    return Receipt(**base)


TODAY = date(2026, 12, 9)


def test_consistent_receipt_has_no_warnings():
    assert check_receipt(make_receipt(), today=TODAY) == []


def test_missing_total_is_flagged():
    warnings = check_receipt(make_receipt(total=None), today=TODAY)
    assert any("總金額" in w for w in warnings)


def test_items_not_matching_total_is_flagged():
    warnings = check_receipt(make_receipt(total=250), today=TODAY)
    assert any("明細加總" in w for w in warnings)


def test_items_compared_with_subtotal_when_present():
    receipt = make_receipt(subtotal=230, tax=12, total=242)
    assert check_receipt(receipt, today=TODAY) == []


def test_subtotal_plus_tax_not_matching_total_is_flagged():
    receipt = make_receipt(subtotal=230, tax=12, total=300)
    warnings = check_receipt(receipt, today=TODAY)
    assert any("未稅金額＋稅額" in w for w in warnings)


def test_item_quantity_times_price_mismatch_is_flagged():
    items = [LineItem(description="雞腿便當", quantity=2, unit_price=100, amount=180)]
    warnings = check_receipt(make_receipt(items=items, total=180), today=TODAY)
    assert any("雞腿便當" in w for w in warnings)


def test_unparseable_date_is_flagged():
    warnings = check_receipt(make_receipt(issue_date="115/11/20"), today=TODAY)
    assert any("日期" in w for w in warnings)


def test_future_date_is_flagged():
    warnings = check_receipt(make_receipt(issue_date="2027-01-05"), today=TODAY)
    assert any("未來" in w for w in warnings)


def test_suspiciously_old_date_suggests_roc_year():
    warnings = check_receipt(make_receipt(issue_date="0115-11-20"), today=TODAY)
    assert any("民國" in w for w in warnings)


def test_invalid_tax_id_is_flagged():
    warnings = check_receipt(make_receipt(vendor_tax_id="22099132"), today=TODAY)
    assert any("統一編號" in w for w in warnings)


def test_valid_tax_id_passes():
    assert check_receipt(make_receipt(vendor_tax_id="22099131"), today=TODAY) == []


def test_uniform_invoice_number_format_is_checked():
    receipt = make_receipt(document_type="統一發票", document_number="AB1234567")
    warnings = check_receipt(receipt, today=TODAY)
    assert any("發票號碼" in w for w in warnings)


def test_uniform_invoice_number_with_dash_passes():
    receipt = make_receipt(document_type="統一發票", document_number="AB-12345678")
    assert check_receipt(receipt, today=TODAY) == []


def test_tw_tax_id_checksum():
    assert is_valid_tw_tax_id("22099131")
    assert not is_valid_tw_tax_id("22099132")
    assert not is_valid_tw_tax_id("1234")
    assert not is_valid_tw_tax_id("2209913A")


def test_tw_tax_id_seventh_digit_seven_rule():
    # 第 7 碼為 7 時，乘積 28 的位數和可算 1 或 0，兩種總和其中之一能被 5 整除即有效。
    candidates = [f"{n:06d}7{d}" for n in range(0, 200) for d in range(10)]
    valid = [c for c in candidates if is_valid_tw_tax_id(c)]
    assert valid, "至少要有一組第 7 碼為 7 的有效編號"
    # 一般號碼每個前綴有 2 種結尾數字有效；第 7 碼為 7 時兩種總和都可，應有 4 種。
    by_prefix: dict[str, int] = {}
    for c in valid:
        by_prefix[c[:6]] = by_prefix.get(c[:6], 0) + 1
    assert set(by_prefix.values()) <= {4}
