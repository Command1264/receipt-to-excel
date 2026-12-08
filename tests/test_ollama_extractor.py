import json

import httpx
import pytest

from receipt_to_excel.errors import ExtractionError
from receipt_to_excel.ollama_extractor import OllamaExtractor

RECEIPT_JSON = {
    "document_type": "收據",
    "vendor_name": "好味道便當店",
    "vendor_tax_id": None,
    "document_number": None,
    "issue_date": "2026-11-20",
    "currency": "TWD",
    "subtotal": None,
    "tax": None,
    "total": 230,
    "items": [{"description": "雞腿便當", "quantity": 2, "unit_price": 100, "amount": 200}],
}


def make_extractor(handler) -> OllamaExtractor:
    return OllamaExtractor(model="test-vl", transport=httpx.MockTransport(handler))


def test_sends_image_and_schema_and_parses_reply():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"content": json.dumps(RECEIPT_JSON)}})

    receipt = make_extractor(handler).extract(b"\x89PNGfake", "image/png")

    assert receipt.vendor_name == "好味道便當店"
    assert captured["path"] == "/api/chat"
    body = captured["body"]
    assert body["model"] == "test-vl"
    assert body["stream"] is False
    assert body["format"]["type"] == "object"
    assert len(body["messages"][1]["images"]) == 1


def test_missing_model_gives_pull_hint():
    extractor = make_extractor(lambda r: httpx.Response(404, json={"error": "model not found"}))
    with pytest.raises(ExtractionError, match="ollama pull test-vl"):
        extractor.extract(b"img", "image/png")


def test_connection_refused_gives_actionable_message():
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(ExtractionError, match="Ollama"):
        make_extractor(handler).extract(b"img", "image/png")


def test_malformed_reply_becomes_extraction_error():
    extractor = make_extractor(
        lambda r: httpx.Response(200, json={"message": {"content": '{"total": "abc"}'}})
    )
    with pytest.raises(ExtractionError, match="格式不符"):
        extractor.extract(b"img", "image/png")


def test_pdf_pages_are_rendered_to_png(tmp_path):
    from PIL import Image

    pdf_path = tmp_path / "two-pages.pdf"
    pages = [Image.new("RGB", (200, 100), "white"), Image.new("RGB", (200, 100), "white")]
    pages[0].save(pdf_path, save_all=True, append_images=pages[1:])

    captured = {}

    def handler(request):
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"content": json.dumps(RECEIPT_JSON)}})

    make_extractor(handler).extract(pdf_path.read_bytes(), "application/pdf")
    assert len(captured["body"]["messages"][1]["images"]) == 2


def test_corrupt_pdf_becomes_extraction_error():
    with pytest.raises(ExtractionError, match="PDF"):
        make_extractor(lambda r: httpx.Response(500)).extract(b"%PDF-broken", "application/pdf")
