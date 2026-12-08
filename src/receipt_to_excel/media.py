"""依檔案內容（不是副檔名）判斷格式。"""

from __future__ import annotations

SUPPORTED_TYPES = ("image/png", "image/jpeg", "image/webp", "application/pdf")


class UnsupportedFileError(Exception):
    pass


def detect_media_type(name: str, data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    raise UnsupportedFileError(f"不支援的檔案類型：{name}（只接受 PNG、JPEG、WebP、PDF）")
