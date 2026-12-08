"""命令列入口：把一個資料夾裡的單據批次轉成一個 Excel 檔。

receipt-to-excel samples/ -o output/receipts.xlsx
receipt-to-excel samples/ -o output/receipts.xlsx --provider ollama --model qwen2.5vl:7b
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .claude_extractor import DEFAULT_CLAUDE_MODEL, ClaudeExtractor
from .excel import write_workbook
from .ollama_extractor import DEFAULT_OLLAMA_MODEL, DEFAULT_OLLAMA_URL, OllamaExtractor
from .pipeline import InputFile, process_files

SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".pdf"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="把單據照片與 PDF 轉成 Excel")
    parser.add_argument("inputs", nargs="+", type=Path, help="單據檔案或資料夾")
    parser.add_argument("-o", "--output", type=Path, required=True, help="輸出的 .xlsx 路徑")
    parser.add_argument("--provider", choices=["claude", "ollama"], default="claude")
    parser.add_argument("--model", help="模型名稱（預設依 provider 而定）")
    parser.add_argument("--ollama-url", default=DEFAULT_OLLAMA_URL)
    parser.add_argument("--language", choices=["zh", "en"], default="zh", help="Excel 標題語言")
    args = parser.parse_args(argv)

    paths = _collect(args.inputs)
    if not paths:
        print("找不到任何 PNG、JPEG、WebP 或 PDF 檔案。", file=sys.stderr)
        return 2

    if args.provider == "claude":
        extractor = ClaudeExtractor(model=args.model or DEFAULT_CLAUDE_MODEL)
    else:
        extractor = OllamaExtractor(
            model=args.model or DEFAULT_OLLAMA_MODEL, base_url=args.ollama_url
        )

    files = [InputFile(p.name, p.read_bytes()) for p in paths]
    results = process_files(
        files,
        extractor,
        on_progress=lambda done, total, name: print(f"[{done}/{total}] {name}", file=sys.stderr),
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_workbook(results, args.output, language=args.language)

    failed = sum(r.status == "failed" for r in results)
    review = sum(r.status == "needs_review" for r in results)
    print(f"完成：{len(results)} 個檔案，需核對 {review}，失敗 {failed} → {args.output}")
    return 1 if failed else 0


def _collect(inputs: list[Path]) -> list[Path]:
    paths: list[Path] = []
    for item in inputs:
        if item.is_dir():
            paths.extend(sorted(p for p in item.iterdir() if p.suffix.lower() in SUFFIXES))
        elif item.is_file():
            paths.append(item)
        else:
            print(f"略過不存在的路徑：{item}", file=sys.stderr)
    return paths


if __name__ == "__main__":
    raise SystemExit(main())
