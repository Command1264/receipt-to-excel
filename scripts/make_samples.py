"""產生示範用的假單據（全部虛構，不含真實店家或個資）。

    python scripts/make_samples.py

需要 Pillow 與可顯示中文的字型（Windows 內建微軟正黑體 msjh.ttc）。
輸出到 samples/：
- tw-receipt-bento.png   中文收據照片（民國日期、統一編號）
- tw-receipt-mistake.png 中文收據，明細加總故意與總金額不符，用來示範「需核對」
- en-invoice-northwind.pdf     英文 invoice PDF（含稅）
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "samples"
FONT_CANDIDATES = [
    Path("C:/Windows/Fonts/msjh.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
]


def font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    sys.exit("找不到中文字型：請在 FONT_CANDIDATES 加入本機字型路徑。")


def receipt_image(lines: list[tuple[str, str]], path: Path) -> None:
    width, height = 620, 120 + 46 * len(lines)
    img = Image.new("RGB", (width, height), "#fbfaf5")
    draw = ImageDraw.Draw(img)
    y = 40
    for left, right in lines:
        size = 34 if y == 40 else 26
        draw.text((40, y), left, font=font(size), fill="#222")
        if right:
            w = draw.textlength(right, font=font(size))
            draw.text((width - 40 - w, y), right, font=font(size), fill="#222")
        y += 46
    draw.text((40, height - 50), "SAMPLE 範例單據 — 虛構資料", font=font(18), fill="#999")
    img.rotate(1.5, expand=True, fillcolor="#d9d4c7").save(path)


def invoice_pdf(path: Path) -> None:
    img = Image.new("RGB", (1240, 1754), "white")  # A4 @150 dpi
    d = ImageDraw.Draw(img)
    d.text((100, 100), "INVOICE", font=font(64), fill="#1f3864")
    d.text((100, 200), "Northwind Sample Studio LLC", font=font(30), fill="#222")
    d.text((100, 245), "100 Example Street, Springfield", font=font(24), fill="#555")
    d.text((800, 200), "Invoice #: NW-2026-0142", font=font(26), fill="#222")
    d.text((800, 245), "Date: November 28, 2026", font=font(26), fill="#222")
    d.text((100, 340), "Bill to: Example Bakery Co.", font=font(26), fill="#222")

    rows = [
        ("Description", "Qty", "Unit price", "Amount"),
        ("Website maintenance (Nov)", "1", "480.00", "480.00"),
        ("Product photo retouching", "12", "15.00", "180.00"),
        ("Hosting renewal", "1", "90.00", "90.00"),
    ]
    y = 460
    for i, (desc, qty, price, amount) in enumerate(rows):
        f = font(26)
        color = "#1f3864" if i == 0 else "#222"
        d.text((100, y), desc, font=f, fill=color)
        d.text((720, y), qty, font=f, fill=color)
        d.text((830, y), price, font=f, fill=color)
        d.text((1020, y), amount, font=f, fill=color)
        y += 60
        if i == 0:
            d.line((100, y - 12, 1140, y - 12), fill="#1f3864", width=2)
    d.line((700, y + 10, 1140, y + 10), fill="#999", width=1)
    for label, value in (("Subtotal", "750.00"), ("Tax (8%)", "60.00"), ("Total (USD)", "$810.00")):
        y += 55
        d.text((720, y), label, font=font(26), fill="#222")
        d.text((1020, y), value, font=font(26), fill="#222")
    d.text((100, 1650), "SAMPLE — fictional data for demonstration", font=font(20), fill="#999")
    img.save(path, "PDF", resolution=150)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    receipt_image(
        [
            ("小樹屋便當（範例）", ""),
            ("統一編號：12345676", ""),
            ("日期：115/11/20  14:32", ""),
            ("單號：A-000318", ""),
            ("--------------------------------", ""),
            ("雞腿便當 x2", "200"),
            ("排骨便當 x1", "95"),
            ("冬瓜茶 x3", "60"),
            ("--------------------------------", ""),
            ("合計", "NT$355"),
        ],
        OUT / "tw-receipt-bento.png",
    )
    receipt_image(
        [
            ("晨光文具行（範例）", ""),
            ("日期：115/12/02", ""),
            ("--------------------------------", ""),
            ("A4 影印紙 x2", "260"),
            ("原子筆 x10", "150"),
            ("--------------------------------", ""),
            ("合計", "NT$420"),
        ],
        OUT / "tw-receipt-mistake.png",
    )
    invoice_pdf(OUT / "en-invoice-northwind.pdf")
    print(f"已產生示範單據：{OUT}")


if __name__ == "__main__":
    main()
