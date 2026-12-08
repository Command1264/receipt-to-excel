"""單據資料模型：AI 擷取的結果與每個檔案的處理結果。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str = Field(description="品名或服務項目，照單據原文")
    quantity: float | None = Field(default=None, description="數量；看不到時為 null")
    unit_price: float | None = Field(default=None, description="單價；看不到時為 null")
    amount: float | None = Field(default=None, description="這一行的金額；看不到時為 null")


class Receipt(BaseModel):
    document_type: str = Field(
        description="單據類型，例如：統一發票、收據、估價單、invoice、receipt"
    )
    vendor_name: str | None = Field(description="開立單據的店家或公司名稱")
    vendor_tax_id: str | None = Field(description="賣方統一編號（8 碼數字）；沒有時為 null")
    document_number: str | None = Field(description="單據號碼；統一發票為 2 個英文字母加 8 碼數字")
    issue_date: str | None = Field(description="開立日期，西元 YYYY-MM-DD；民國年要換算")
    currency: str | None = Field(description="ISO 4217 幣別代碼，例如 TWD、USD")
    subtotal: float | None = Field(description="未稅金額；單據沒有分開列出時為 null")
    tax: float | None = Field(description="稅額；單據沒有分開列出時為 null")
    total: float | None = Field(description="應付總金額")
    items: list[LineItem] = Field(description="明細項目；看不到明細時為空陣列")


class ExtractionResult(BaseModel):
    """一個輸入檔案的處理結果：成功時有 receipt，失敗時有 error。"""

    source_name: str
    receipt: Receipt | None = None
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None

    @property
    def status(self) -> str:
        if self.error is not None:
            return "failed"
        if self.warnings:
            return "needs_review"
        return "ok"
