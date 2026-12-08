import json
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from receipt_to_excel.claude_extractor import MAX_IMAGE_BYTES, ClaudeExtractor
from receipt_to_excel.errors import ExtractionError

RECEIPT_JSON = {
    "document_type": "invoice",
    "vendor_name": "Acme Ltd",
    "vendor_tax_id": None,
    "document_number": "INV-001",
    "issue_date": "2026-11-30",
    "currency": "USD",
    "subtotal": 100,
    "tax": 5,
    "total": 105,
    "items": [{"description": "Consulting", "quantity": 1, "unit_price": 100, "amount": 100}],
}


def text_response(text: str, stop_reason: str = "end_turn"):
    return SimpleNamespace(
        stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)]
    )


class FakeClient:
    def __init__(self, result):
        self.result = result
        self.kwargs = None
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.kwargs = kwargs
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_image_request_shape_and_parsed_result():
    client = FakeClient(text_response(json.dumps(RECEIPT_JSON)))
    receipt = ClaudeExtractor(client=client).extract(b"\x89PNGfake", "image/png")

    assert receipt.total == 105
    kwargs = client.kwargs
    assert kwargs["model"] == "claude-opus-5-5"
    assert kwargs["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in kwargs["betas"]
    assert kwargs["output_config"]["format"]["type"] == "json_schema"
    assert kwargs["output_config"]["effort"] == "medium"
    block = kwargs["messages"][0]["content"][0]
    assert block["type"] == "image"
    assert block["source"]["media_type"] == "image/png"


def test_pdf_is_sent_as_document_block():
    client = FakeClient(text_response(json.dumps(RECEIPT_JSON)))
    ClaudeExtractor(client=client).extract(b"%PDF-1.7 fake", "application/pdf")
    block = client.kwargs["messages"][0]["content"][0]
    assert block["type"] == "document"
    assert block["source"]["media_type"] == "application/pdf"


def test_schema_forbids_extra_properties():
    client = FakeClient(text_response(json.dumps(RECEIPT_JSON)))
    ClaudeExtractor(client=client).extract(b"img", "image/png")
    schema = client.kwargs["output_config"]["format"]["schema"]
    assert schema["additionalProperties"] is False


def test_refusal_becomes_extraction_error():
    client = FakeClient(text_response("", stop_reason="refusal"))
    with pytest.raises(ExtractionError, match="拒絕"):
        ClaudeExtractor(client=client).extract(b"img", "image/png")


def test_truncated_output_becomes_extraction_error():
    client = FakeClient(text_response('{"document_type": "inv', stop_reason="max_tokens"))
    with pytest.raises(ExtractionError, match="長度上限"):
        ClaudeExtractor(client=client).extract(b"img", "image/png")


def test_invalid_json_becomes_extraction_error():
    client = FakeClient(text_response('{"total": "abc"}'))
    with pytest.raises(ExtractionError, match="格式不符"):
        ClaudeExtractor(client=client).extract(b"img", "image/png")


def test_oversized_image_is_rejected_before_calling_api():
    client = FakeClient(text_response(json.dumps(RECEIPT_JSON)))
    with pytest.raises(ExtractionError, match="5 MB"):
        ClaudeExtractor(client=client).extract(b"x" * (MAX_IMAGE_BYTES + 1), "image/png")
    assert client.kwargs is None


def test_authentication_error_has_login_hint():
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.AuthenticationError(
        "invalid x-api-key", response=httpx.Response(401, request=request), body=None
    )
    with pytest.raises(ExtractionError, match="ant auth login"):
        ClaudeExtractor(client=FakeClient(error)).extract(b"img", "image/png")


def test_connection_error_becomes_extraction_error():
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.APIConnectionError(request=request)
    with pytest.raises(ExtractionError, match="網路"):
        ClaudeExtractor(client=FakeClient(error)).extract(b"img", "image/png")
