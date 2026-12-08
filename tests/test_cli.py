from openpyxl import load_workbook

from receipt_to_excel import cli

RECEIPT = {
    "document_type": "收據",
    "vendor_name": "店",
    "vendor_tax_id": None,
    "document_number": None,
    "issue_date": "2026-11-20",
    "currency": "TWD",
    "subtotal": None,
    "tax": None,
    "total": 100,
    "items": [{"description": "A", "quantity": 1, "unit_price": 100, "amount": 100}],
}


class FakeClaude:
    def __init__(self, model):
        self.model = model

    def extract(self, data, media_type):
        from receipt_to_excel.models import Receipt

        return Receipt.model_validate(RECEIPT)


def test_cli_converts_folder(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "ClaudeExtractor", FakeClaude)
    (tmp_path / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n0000")
    (tmp_path / "notes.txt").write_text("skip me")
    out = tmp_path / "out" / "r.xlsx"

    assert cli.main([str(tmp_path), "-o", str(out)]) == 0

    ws = load_workbook(out)["單據彙總"]
    assert ws.max_row == 2
    assert ws["A2"].value == "a.png"


def test_cli_returns_1_when_a_file_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "ClaudeExtractor", FakeClaude)
    (tmp_path / "bad.pdf").write_bytes(b"not a pdf")
    assert cli.main([str(tmp_path / "bad.pdf"), "-o", str(tmp_path / "r.xlsx")]) == 1


def test_cli_returns_2_when_nothing_found(tmp_path):
    assert cli.main([str(tmp_path), "-o", str(tmp_path / "r.xlsx")]) == 2
