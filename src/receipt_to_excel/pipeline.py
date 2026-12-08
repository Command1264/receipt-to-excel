"""批次處理：每個檔案判斷格式、交給 AI 擷取、做合理性檢查。"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from .errors import ExtractionError
from .media import UnsupportedFileError, detect_media_type
from .models import ExtractionResult, Receipt
from .validation import check_receipt


class Extractor(Protocol):
    def extract(self, data: bytes, media_type: str) -> Receipt: ...


@dataclass(frozen=True)
class InputFile:
    name: str
    data: bytes


ProgressCallback = Callable[[int, int, str], None]


def process_files(
    files: Iterable[InputFile],
    extractor: Extractor,
    *,
    today: date | None = None,
    on_progress: ProgressCallback | None = None,
) -> list[ExtractionResult]:
    files = list(files)
    results: list[ExtractionResult] = []
    for index, file in enumerate(files, start=1):
        results.append(_process_one(file, extractor, today))
        if on_progress is not None:
            on_progress(index, len(files), file.name)
    return results


def _process_one(file: InputFile, extractor: Extractor, today: date | None) -> ExtractionResult:
    if not file.data:
        return ExtractionResult(source_name=file.name, error="檔案是空的")
    try:
        media_type = detect_media_type(file.name, file.data)
        receipt = extractor.extract(file.data, media_type)
    except (UnsupportedFileError, ExtractionError) as exc:
        return ExtractionResult(source_name=file.name, error=str(exc))
    return ExtractionResult(
        source_name=file.name,
        receipt=receipt,
        warnings=check_receipt(receipt, today=today),
    )
