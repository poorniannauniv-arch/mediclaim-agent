from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz

from config import settings


@dataclass
class ExtractedPage:

    page_number: int

    text: str

    extraction_method: str

    confidence: float


@dataclass
class ExtractedDocument:

    file_name: str

    file_path: str

    pages: list[ExtractedPage]

    full_text: str

    extraction_method: str


class PDFExtractor:

    def __init__(
        self,
        ocr_enabled: bool | None = None,
    ):

        self.ocr_enabled = (
            settings.ocr_enabled
            if ocr_enabled is None
            else ocr_enabled
        )

    def _validate_file(
        self,
        file_path: Path,
    ):

        if not file_path.exists():

            raise FileNotFoundError(
                f"Document does not exist: "
                f"{file_path}"
            )

        if not file_path.is_file():

            raise ValueError(
                f"Not a file: {file_path}"
            )

        size_mb = (
            file_path.stat().st_size
            / (
                1024 * 1024
            )
        )

        if size_mb > (
            settings.max_document_size_mb
        ):

            raise ValueError(
                f"Document exceeds maximum "
                f"size of "
                f"{settings.max_document_size_mb} MB"
            )

        if (
            file_path.suffix.lower()
            != ".pdf"
        ):

            raise ValueError(
                "Only PDF documents are "
                "supported by this extractor."
            )

    def extract(
        self,
        file_path: str | Path,
    ) -> ExtractedDocument:

        path = Path(
            file_path
        )

        self._validate_file(path)

        document = fitz.open(
            str(path)
        )

        pages = []

        used_ocr = False

        for index, page in enumerate(
            document
        ):

            text = page.get_text(
                "text"
            ).strip()

            if (
                len(text)
                >= settings.ocr_min_text_per_page
            ):

                pages.append(
                    ExtractedPage(
                        page_number=index + 1,
                        text=text,
                        extraction_method="TEXT",
                        confidence=1.0,
                    )
                )

                continue

            if not self.ocr_enabled:

                pages.append(
                    ExtractedPage(
                        page_number=index + 1,
                        text=text,
                        extraction_method="TEXT_EMPTY",
                        confidence=0.2,
                    )
                )

                continue

            try:

                from ingestion.ocr import (
                    OCRExtractor,
                )

                ocr = OCRExtractor()

                ocr_text = (
                    ocr.extract_page(
                        page
                    )
                )

                pages.append(
                    ExtractedPage(
                        page_number=index + 1,
                        text=ocr_text,
                        extraction_method="OCR",
                        confidence=0.85,
                    )
                )

                used_ocr = True

            except Exception as exc:

                pages.append(
                    ExtractedPage(
                        page_number=index + 1,
                        text=text,
                        extraction_method=(
                            "OCR_FAILED"
                        ),
                        confidence=0.1,
                    )
                )

                print(
                    "[OCR WARNING]",
                    exc,
                )

        document.close()

        full_text = "\n\n".join(
            (
                f"--- PAGE "
                f"{page.page_number} ---\n"
                f"{page.text}"
            )
            for page in pages
        )

        method = (
            "OCR"
            if used_ocr
            else "TEXT"
        )

        return ExtractedDocument(
            file_name=path.name,
            file_path=str(path),
            pages=pages,
            full_text=full_text,
            extraction_method=method,
        )