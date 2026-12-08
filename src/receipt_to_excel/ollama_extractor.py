"""用本機 Ollama 視覺模型擷取：單據不離開這台電腦。"""

from __future__ import annotations

import base64
import io

import httpx
from pydantic import ValidationError

from .errors import ExtractionError
from .models import Receipt
from .prompt import EXTRACTION_INSTRUCTIONS

DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_OLLAMA_MODEL = "qwen2.5vl:7b"
# PDF 轉成圖片送出；單據很少超過幾頁，限制頁數避免把整本文件塞給小模型。
MAX_PDF_PAGES = 4
PDF_RENDER_SCALE = 2.0


class OllamaExtractor:
    def __init__(
        self,
        model: str = DEFAULT_OLLAMA_MODEL,
        base_url: str = DEFAULT_OLLAMA_URL,
        *,
        timeout: float = 300.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.model = model
        self._client = httpx.Client(base_url=base_url, timeout=timeout, transport=transport)

    def extract(self, data: bytes, media_type: str) -> Receipt:
        images = _pdf_to_png_pages(data) if media_type == "application/pdf" else [data]
        payload = {
            "model": self.model,
            "stream": False,
            "format": Receipt.model_json_schema(),
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": EXTRACTION_INSTRUCTIONS},
                {
                    "role": "user",
                    "content": "Extract the document data as JSON.",
                    "images": [base64.b64encode(image).decode("ascii") for image in images],
                },
            ],
        }
        try:
            response = self._client.post("/api/chat", json=payload)
        except httpx.ConnectError as exc:
            raise ExtractionError(
                f"連不上 Ollama（{self._client.base_url}）。請確認已安裝並啟動 Ollama。"
            ) from exc
        except httpx.TimeoutException as exc:
            raise ExtractionError("Ollama 回應逾時，可改用較小的模型或較少頁數的檔案。") from exc

        if response.status_code == 404:
            raise ExtractionError(
                f"Ollama 找不到模型 {self.model}，請先執行：ollama pull {self.model}"
            )
        if response.status_code != 200:
            raise ExtractionError(f"Ollama 回傳錯誤 {response.status_code}：{response.text[:200]}")

        content = response.json().get("message", {}).get("content", "")
        try:
            return Receipt.model_validate_json(content)
        except ValidationError as exc:
            raise ExtractionError(f"模型回傳的資料格式不符：{exc.errors()[0]['msg']}") from exc


def _pdf_to_png_pages(data: bytes) -> list[bytes]:
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise ExtractionError(f"PDF 無法開啟：{exc}") from exc
    try:
        if len(pdf) == 0:
            raise ExtractionError("PDF 沒有任何頁面")
        pages = []
        for index in range(min(len(pdf), MAX_PDF_PAGES)):
            image = pdf[index].render(scale=PDF_RENDER_SCALE).to_pil()
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            pages.append(buffer.getvalue())
        return pages
    finally:
        pdf.close()
