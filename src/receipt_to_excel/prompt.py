"""Claude 與 Ollama 共用的擷取指示。"""

EXTRACTION_INSTRUCTIONS = """\
You read one business document (receipt, Taiwan uniform invoice 統一發票, estimate, or invoice)
and return its data in the given JSON schema. The output goes into an accounting spreadsheet,
so a wrong number is worse than a missing one.

Rules:
- Copy text as it appears on the document (keep Chinese as Chinese). Do not translate names.
- If a field is not on the document or you cannot read it with confidence, use null.
  Never guess a value.
- Dates: output YYYY-MM-DD in the Western calendar. Taiwan documents often use the ROC
  calendar (民國): add 1911 to the year, e.g. 115/11/20 -> 2026-11-20.
- Amounts: plain numbers without currency symbols or thousands separators.
- currency: ISO 4217 code. Use TWD for NT$, 元, or Taiwan documents without a symbol.
- subtotal and tax: only when the document prints them separately; otherwise null.
- vendor_tax_id: the seller's 8-digit 統一編號 only, not the buyer's.
- items: one entry per printed line item, in order. Use an empty list when there are none.
- document_type: a short label in the document's language, e.g. 統一發票, 收據, invoice.
"""
