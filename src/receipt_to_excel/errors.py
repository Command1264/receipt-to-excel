"""可預期、可以顯示給使用者的錯誤。"""


class ExtractionError(Exception):
    """單一檔案擷取失敗（API 錯誤、模型拒答、回傳格式不符等）；批次中的其他檔案繼續處理。"""
