"""Streamlit 網頁：上傳單據 → AI 擷取 → 預覽 → 下載 Excel。

執行：streamlit run app.py
"""

from __future__ import annotations

import io

import streamlit as st

from receipt_to_excel.claude_extractor import DEFAULT_CLAUDE_MODEL, ClaudeExtractor
from receipt_to_excel.excel import write_workbook
from receipt_to_excel.models import ExtractionResult
from receipt_to_excel.ollama_extractor import (
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_OLLAMA_URL,
    OllamaExtractor,
)
from receipt_to_excel.pipeline import InputFile, process_files

STATUS_LABEL = {"ok": "✅ 成功", "needs_review": "⚠️ 需核對", "failed": "❌ 失敗"}

st.set_page_config(page_title="單據轉 Excel", page_icon="🧾", layout="wide")
st.title("🧾 單據轉 Excel")
st.caption(
    "上傳發票、收據或 invoice 的照片或 PDF，AI 讀出店家、日期、金額與明細，整理成一個 Excel 檔。"
)

with st.sidebar:
    st.header("設定")
    provider = st.radio(
        "AI 模型",
        ["Claude（雲端）", "Ollama（本機）"],
        help="Claude 準確度較高；Ollama 在這台電腦上執行，單據不會離開電腦。",
    )
    if provider.startswith("Claude"):
        model = st.text_input("Claude 模型", DEFAULT_CLAUDE_MODEL)
        st.caption("登入方式：在終端機執行 `ant auth login`，或設定環境變數 `ANTHROPIC_API_KEY`。")
    else:
        model = st.text_input("Ollama 模型", DEFAULT_OLLAMA_MODEL)
        ollama_url = st.text_input("Ollama 位址", DEFAULT_OLLAMA_URL)
    language = st.radio("Excel 標題語言", ["中文", "English"], horizontal=True)

uploads = st.file_uploader(
    "選擇單據檔案（可多選）",
    type=["png", "jpg", "jpeg", "webp", "pdf"],
    accept_multiple_files=True,
)

if st.button("開始轉換", type="primary", disabled=not uploads):
    if provider.startswith("Claude"):
        extractor = ClaudeExtractor(model=model)
    else:
        extractor = OllamaExtractor(model=model, base_url=ollama_url)

    progress = st.progress(0.0, text="準備中…")

    def on_progress(done: int, total: int, name: str) -> None:
        progress.progress(done / total, text=f"已處理 {done}/{total}：{name}")

    files = [InputFile(u.name, u.getvalue()) for u in uploads]
    st.session_state["results"] = process_files(files, extractor, on_progress=on_progress)
    progress.empty()

results: list[ExtractionResult] = st.session_state.get("results", [])
if results:
    counts = {s: sum(r.status == s for r in results) for s in STATUS_LABEL}
    c1, c2, c3 = st.columns(3)
    c1.metric("成功", counts["ok"])
    c2.metric("需核對", counts["needs_review"])
    c3.metric("失敗", counts["failed"])

    st.dataframe(
        [
            {
                "檔名": r.source_name,
                "狀態": STATUS_LABEL[r.status],
                "店家": r.receipt.vendor_name if r.receipt else None,
                "日期": r.receipt.issue_date if r.receipt else None,
                "幣別": r.receipt.currency if r.receipt else None,
                "總金額": r.receipt.total if r.receipt else None,
                "待核對事項": r.error or "；".join(r.warnings) or None,
            }
            for r in results
        ],
        width="stretch",
        hide_index=True,
    )

    for r in results:
        if r.receipt and r.receipt.items:
            with st.expander(f"{r.source_name} 明細（{len(r.receipt.items)} 筆）"):
                st.dataframe(
                    [item.model_dump() for item in r.receipt.items],
                    width="stretch",
                    hide_index=True,
                )

    buffer = io.BytesIO()
    write_workbook(results, buffer, language="en" if language == "English" else "zh")
    st.download_button(
        "下載 Excel",
        data=buffer.getvalue(),
        file_name="receipts.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )
