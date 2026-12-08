"""用 Claude API 擷取：直接讀圖片與 PDF，回傳符合 JSON schema 的結果。"""

from __future__ import annotations

import base64
from typing import Any

import anthropic
from pydantic import ValidationError

from .errors import ExtractionError
from .models import Receipt
from .prompt import EXTRACTION_INSTRUCTIONS

DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"
# API 限制：單張圖片 5 MB、單次請求 32 MB（PDF 以 base64 送出會再膨脹約 1/3）。
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_PDF_BYTES = 24 * 1024 * 1024
FALLBACK_BETA = "server-side-fallback-2026-07-01"
_OUTPUT_SCHEMA = anthropic.transform_schema(Receipt.model_json_schema())


class ClaudeExtractor:
    def __init__(
        self,
        model: str = DEFAULT_CLAUDE_MODEL,
        *,
        effort: str = "medium",
        client: Any | None = None,
    ) -> None:
        self.model = model
        self.effort = effort
        # 不傳 client 時，SDK 依序讀 ANTHROPIC_API_KEY 或 `ant auth login` 的登入資料。
        self._client = client if client is not None else anthropic.Anthropic()

    def extract(self, data: bytes, media_type: str) -> Receipt:
        try:
            response = self._client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=EXTRACTION_INSTRUCTIONS,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            _file_block(data, media_type),
                            {"type": "text", "text": "Extract the document data."},
                        ],
                    }
                ],
                output_config={
                    "effort": self.effort,
                    "format": {"type": "json_schema", "schema": _OUTPUT_SCHEMA},
                },
                # 模型因安全政策拒答時，由伺服器改用預設的備援模型重試。
                fallbacks="default",
                betas=[FALLBACK_BETA],
            )
        except anthropic.AuthenticationError as exc:
            raise ExtractionError(
                "Claude API 驗證失敗：請執行 `ant auth login`，或設定 ANTHROPIC_API_KEY。"
            ) from exc
        except anthropic.CredentialsError as exc:
            raise ExtractionError(
                "找不到 Claude API 登入資料：請執行 `ant auth login`，或設定 ANTHROPIC_API_KEY。"
            ) from exc
        except anthropic.RateLimitError as exc:
            raise ExtractionError("Claude API 達到速率上限，請稍後再試。") from exc
        except anthropic.BadRequestError as exc:
            raise ExtractionError(f"Claude API 拒絕這個請求：{exc.message}") from exc
        except anthropic.APIStatusError as exc:
            raise ExtractionError(f"Claude API 錯誤 {exc.status_code}：{exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise ExtractionError("連不上 Claude API，請檢查網路連線。") from exc

        return _parse_response(response)


def _file_block(data: bytes, media_type: str) -> dict[str, Any]:
    encoded = base64.standard_b64encode(data).decode("ascii")
    if media_type == "application/pdf":
        if len(data) > MAX_PDF_BYTES:
            raise ExtractionError("PDF 超過 24 MB，請先拆分或壓縮。")
        source = {"type": "base64", "media_type": media_type, "data": encoded}
        return {"type": "document", "source": source}
    if len(data) > MAX_IMAGE_BYTES:
        raise ExtractionError("圖片超過 5 MB，請先縮小解析度。")
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": media_type, "data": encoded},
    }


def _parse_response(response: Any) -> Receipt:
    if response.stop_reason == "refusal":
        raise ExtractionError("模型拒絕處理這份文件。")
    if response.stop_reason == "max_tokens":
        raise ExtractionError("回應超過長度上限，文件可能太長，請拆分後再試。")
    text = next((block.text for block in response.content if block.type == "text"), None)
    if text is None:
        raise ExtractionError("模型沒有回傳資料。")
    try:
        return Receipt.model_validate_json(text)
    except ValidationError as exc:
        raise ExtractionError(f"模型回傳的資料格式不符：{exc.errors()[0]['msg']}") from exc
