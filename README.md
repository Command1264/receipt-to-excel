# Receipt to Excel

Turn photos and PDFs of receipts, Taiwan uniform invoices, and English invoices into one
clean Excel workbook. An AI model reads each document; rule-based checks then flag anything
that does not add up, so you only review the rows marked "Needs review".

[繁體中文說明](docs/README.zh-TW.md) (main version)

## What it does

- Upload many files at once (PNG, JPEG, WebP, PDF) in a local web page, or run a batch from
  the command line.
- Extracts vendor, tax ID, document number, date, currency, subtotal, tax, total, and line items.
- Converts ROC (民國) dates to the Western calendar.
- Cross-checks every document: line items vs. total, subtotal + tax vs. total,
  quantity × unit price, date sanity, Taiwan tax ID checksum, uniform invoice number format.
- Writes a workbook with a summary sheet (color-coded status) and a line-item sheet,
  with real dates and number formats so you can sort and filter right away.
- Two AI back ends: **Claude** (cloud, most accurate) or **Ollama** (runs on your own
  computer, documents never leave it).

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .
ant auth login            # or set ANTHROPIC_API_KEY
.venv\Scripts\streamlit run app.py
```

Command line:

```powershell
.venv\Scripts\receipt-to-excel samples -o output\receipts.xlsx
.venv\Scripts\receipt-to-excel samples -o output\receipts.xlsx --provider ollama --model qwen2.5vl:7b
```

`samples/` holds fictional documents (regenerate with `python scripts/make_samples.py`).

## Development

```powershell
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
.venv\Scripts\ruff check .
```

Tests run without network access or API keys; the AI clients are replaced with fakes.

## License

Not yet chosen.
