# 單據轉 Excel（Receipt to Excel）

主要維護版本。英文摘要見 [README.md](../README.md)，修改共同事實時兩邊一起更新。

把收據、統一發票、英文 invoice 的照片或 PDF，用 AI 讀出內容，整理成一個 Excel 檔。
AI 可能讀錯，所以每張單據都再用規則交叉核對，有問題的列標成「需核對」，使用者只要檢查被標記的列。

## 功能

| 項目 | 說明 |
|---|---|
| 輸入 | PNG、JPEG、WebP、PDF，可一次上傳多個檔案；格式依檔案內容判斷，不看副檔名 |
| 擷取欄位 | 單據類型、店家、統一編號、單據號碼、日期、幣別、未稅金額、稅額、總金額、明細（品名、數量、單價、金額） |
| 日期 | 民國年自動換算成西元 |
| 合理性檢查 | 明細加總與總金額／未稅金額、未稅＋稅額與總金額、數量×單價與金額、日期是否在未來或過早、統一編號檢查碼、統一發票號碼格式 |
| 輸出 | 「單據彙總」工作表（每個檔案一列，綠／黃／紅標示成功、需核對、失敗）與「明細」工作表；日期與金額是真正的日期和數字格式，可直接排序、篩選；標題可選中文或英文 |
| AI 模型 | Claude（雲端，預設 `claude-opus-5-5`）或 Ollama（本機，預設 `qwen2.5vl:7b`，單據不離開電腦） |
| 失敗處理 | 單一檔案失敗不影響其他檔案；錯誤訊息寫在 Excel 的「待核對事項」欄 |

## 安裝與執行（Windows PowerShell）

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .
```

使用 Claude 前先登入（擇一）：

- 在終端機執行 `ant auth login`，用瀏覽器登入 Claude Console 帳號。
- 或設定環境變數 `ANTHROPIC_API_KEY`。

Claude API 依用量計費。以 `claude-opus-5-5` 讀一張單據約需數千個 token，實際費用依單據大小而定。

使用 Ollama 時先安裝 [Ollama](https://ollama.com/)，再下載視覺模型：

```powershell
ollama pull qwen2.5vl:7b
```

啟動網頁：

```powershell
.venv\Scripts\streamlit run app.py
```

命令列批次轉換（適合排程）：

```powershell
.venv\Scripts\receipt-to-excel samples -o output\receipts.xlsx
.venv\Scripts\receipt-to-excel samples -o output\receipts.xlsx --provider ollama
```

結束代碼：全部成功或只有「需核對」為 0，有檔案失敗為 1，找不到檔案為 2。

## 示範單據

`samples/` 裡都是虛構資料，可用 `python scripts/make_samples.py` 重新產生：

- `tw-receipt-bento.png`：中文收據照片，民國日期、統一編號，加總正確。
- `tw-receipt-mistake.png`：明細加總 410 元，但合計寫 420 元，用來示範「需核對」。
- `en-invoice-northwind.pdf`：英文 invoice，含 8% 稅。

## 程式結構

| 檔案 | 職責 |
|---|---|
| `src/receipt_to_excel/models.py` | 單據資料模型（同時是給 AI 的 JSON schema） |
| `src/receipt_to_excel/prompt.py` | Claude 與 Ollama 共用的擷取指示 |
| `src/receipt_to_excel/claude_extractor.py` | Claude API：圖片與 PDF 直接送出，structured outputs 保證回傳格式；被安全政策拒答時由伺服器改用備援模型 |
| `src/receipt_to_excel/ollama_extractor.py` | Ollama：PDF 先轉成圖片（最多 4 頁）再送出 |
| `src/receipt_to_excel/validation.py` | 合理性檢查規則 |
| `src/receipt_to_excel/pipeline.py` | 批次流程與進度回報 |
| `src/receipt_to_excel/excel.py` | 產生 Excel |
| `src/receipt_to_excel/cli.py`、`app.py` | 命令列與 Streamlit 網頁 |

## 開發

```powershell
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
.venv\Scripts\ruff check .
```

測試不連網、不需要 API key：Claude 與 Ollama 都以假的 client 取代。
真的呼叫 AI 的驗證要手動執行（見上方「命令列批次轉換」）。

## 已知限制

- 手寫、嚴重模糊或反光的單據，AI 可能讀錯或讀不到；合理性檢查只能抓出數字對不上的情況，抓不到「讀錯但剛好對得上」的錯誤。
- Claude 單張圖片上限 5 MB，PDF 上限 24 MB；Ollama 只讀 PDF 前 4 頁。
- 本機 Ollama 模型的中文辨識準確度通常低於 Claude，且需要足夠的 GPU 或記憶體。

## 授權

[MIT](../LICENSE)
