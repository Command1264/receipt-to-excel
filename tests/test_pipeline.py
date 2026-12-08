from datetime import date

import pytest

from receipt_to_excel.errors import ExtractionError
from receipt_to_excel.media import UnsupportedFileError, detect_media_type
from receipt_to_excel.models import Receipt
from receipt_to_excel.pipeline import InputFile, process_files

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 16
PDF = b"%PDF-1.7\n" + b"0" * 16
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"0" * 8


def receipt(total=100) -> Receipt:
    return Receipt(
        document_type="收據",
        vendor_name="店",
        vendor_tax_id=None,
        document_number=None,
        issue_date="2026-12-01",
        currency="TWD",
        subtotal=None,
        tax=None,
        total=total,
        items=[],
    )


class FakeExtractor:
    def __init__(self, outcomes):
        self.outcomes = outcomes
        self.calls = []

    def extract(self, data: bytes, media_type: str) -> Receipt:
        self.calls.append(media_type)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.mark.parametrize(
    ("data", "expected"),
    [(PNG, "image/png"), (JPEG, "image/jpeg"), (PDF, "application/pdf"), (WEBP, "image/webp")],
)
def test_detect_media_type_by_content(data, expected):
    assert detect_media_type("whatever.bin", data) == expected


def test_detect_media_type_rejects_unknown_content():
    with pytest.raises(UnsupportedFileError):
        detect_media_type("note.txt", b"hello")


def test_extension_lies_are_ignored():
    assert detect_media_type("scan.pdf", PNG) == "image/png"


def test_each_file_produces_one_result_in_order():
    extractor = FakeExtractor([receipt(), receipt()])
    results = process_files(
        [InputFile("a.png", PNG), InputFile("b.pdf", PDF)], extractor, today=date(2026, 12, 9)
    )
    assert [r.source_name for r in results] == ["a.png", "b.pdf"]
    assert extractor.calls == ["image/png", "application/pdf"]
    assert all(r.error is None for r in results)


def test_extraction_error_does_not_stop_batch():
    extractor = FakeExtractor([ExtractionError("API 逾時"), receipt()])
    results = process_files([InputFile("a.png", PNG), InputFile("b.png", PNG)], extractor)
    assert results[0].error == "API 逾時"
    assert results[0].receipt is None
    assert results[1].receipt is not None


def test_unsupported_file_is_reported_without_calling_model():
    extractor = FakeExtractor([])
    results = process_files([InputFile("note.txt", b"hello")], extractor)
    assert results[0].error is not None
    assert "不支援" in results[0].error
    assert extractor.calls == []


def test_empty_file_is_reported():
    results = process_files([InputFile("empty.png", b"")], FakeExtractor([]))
    assert "空" in results[0].error


def test_validation_warnings_are_attached():
    extractor = FakeExtractor([receipt(total=None)])
    results = process_files([InputFile("a.png", PNG)], extractor, today=date(2026, 12, 9))
    assert any("總金額" in w for w in results[0].warnings)


def test_unexpected_bugs_are_not_swallowed():
    extractor = FakeExtractor([ValueError("bug")])
    with pytest.raises(ValueError):
        process_files([InputFile("a.png", PNG)], extractor)


def test_progress_callback_reports_each_file():
    seen = []
    process_files(
        [InputFile("a.png", PNG), InputFile("b.png", PNG)],
        FakeExtractor([receipt(), receipt()]),
        on_progress=lambda done, total, name: seen.append((done, total, name)),
    )
    assert seen == [(1, 2, "a.png"), (2, 2, "b.png")]
