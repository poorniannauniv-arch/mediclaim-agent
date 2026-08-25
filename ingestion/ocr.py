from __future__ import annotations

import io

import fitz
import pytesseract

from PIL import Image

from config import settings


class OCRExtractor:

    def __init__(self):

        self.language = (
            settings.ocr_language
        )

    def extract_page(
        self,
        page: fitz.Page,
    ) -> str:

        pixmap = page.get_pixmap(
            matrix=fitz.Matrix(
                2.0,
                2.0,
            ),
            alpha=False,
        )

        image_bytes = pixmap.tobytes(
            "png"
        )

        image = Image.open(
            io.BytesIO(
                image_bytes
            )
        )

        text = pytesseract.image_to_string(
            image,
            lang=self.language,
        )

        return text.strip()