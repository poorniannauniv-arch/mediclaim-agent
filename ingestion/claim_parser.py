from __future__ import annotations

import json
import re

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ingestion.document_classifier import (
    DocumentClassifier,
)

from ingestion.pdf_extractor import (
    PDFExtractor,
)


# ============================================================
# CLAIM DOCUMENT
# ============================================================

@dataclass
class ClaimDocument:

    file_name: str

    file_path: str

    document_type: str

    text: str

    extraction_method: str


# ============================================================
# CLAIM DOCUMENT BUNDLE
# ============================================================

@dataclass
class ClaimDocumentBundle:

    documents: list[ClaimDocument] = field(
        default_factory=list
    )

    combined_text: str = ""

    document_types: list[str] = field(
        default_factory=list
    )

    # --------------------------------------------------------
    # Structured claim data
    # --------------------------------------------------------

    claim_json: dict[str, Any] = field(
        default_factory=dict
    )

    clinical: dict[str, Any] = field(
        default_factory=dict
    )


# ============================================================
# CLAIM DOCUMENT PARSER
# ============================================================

class ClaimDocumentParser:

    def __init__(self):

        self.extractor = (
            PDFExtractor()
        )

        self.classifier = (
            DocumentClassifier()
        )

    # ========================================================
    # FIND CLAIM JSON
    # ========================================================

    def _find_claim_json(
        self,
        directory: Path,
    ) -> Path | None:

        candidates = [
            directory / "claim.json",
            directory / "claim_data.json",
            directory / "claim_record.json",
        ]

        for candidate in candidates:

            if candidate.exists():
                return candidate

        return None

    # ========================================================
    # LOAD CLAIM JSON
    # ========================================================

    def _load_claim_json(
        self,
        directory: Path,
    ) -> dict[str, Any]:

        json_path = (
            self._find_claim_json(
                directory
            )
        )

        if json_path is None:

            return {}

        try:

            with open(
                json_path,
                "r",
                encoding="utf-8",
            ) as file:

                data = json.load(
                    file
                )

            if not isinstance(
                data,
                dict,
            ):

                raise ValueError(
                    "Claim JSON root must "
                    "be an object."
                )

            return data

        except json.JSONDecodeError as exc:

            raise ValueError(
                f"Invalid claim JSON: "
                f"{json_path}\n"
                f"{exc}"
            ) from exc

    # ========================================================
    # NORMALIZE PROCEDURE
    # ========================================================

    @staticmethod
    def _normalize_procedure(
        value: Any,
    ) -> str:

        if value is None:
            return ""

        value = str(
            value
        ).strip()

        value = re.sub(
            r"\s+",
            " ",
            value,
        )

        return value

    # ========================================================
    # NORMALIZE ICD
    # ========================================================

    @staticmethod
    def _normalize_icd(
        value: Any,
    ) -> str:

        if value is None:
            return ""

        return re.sub(
            r"\s+",
            "",
            str(value).upper(),
        )

    # ========================================================
    # EXTRACT CLINICAL DATA FROM CLAIM JSON
    # ========================================================

    def _extract_structured_clinical(
        self,
        claim_json: dict[str, Any],
    ) -> dict[str, Any]:

        clinical = (
            claim_json.get(
                "clinical",
                {},
            )
        )

        if not isinstance(
            clinical,
            dict,
        ):

            clinical = {}

        diagnosis = (
            clinical.get(
                "diagnosis"
            )
            or clinical.get(
                "final_diagnosis"
            )
            or clinical.get(
                "provisional_diagnosis"
            )
            or ""
        )

        provisional_diagnosis = (
            clinical.get(
                "provisional_diagnosis"
            )
            or ""
        )

        final_diagnosis = (
            clinical.get(
                "final_diagnosis"
            )
            or ""
        )

        icd10 = (
            clinical.get(
                "icd10"
            )
            or clinical.get(
                "icd10_code"
            )
            or ""
        )

        procedure = (
            clinical.get(
                "procedure"
            )
            or clinical.get(
                "recommended_procedure"
            )
            or clinical.get(
                "procedure_name"
            )
            or ""
        )

        clinical_necessity = (
            clinical.get(
                "clinical_necessity"
            )
        )

        return {

            "diagnosis": str(
                diagnosis
            ).strip(),

            "provisional_diagnosis": str(
                provisional_diagnosis
            ).strip(),

            "final_diagnosis": str(
                final_diagnosis
            ).strip(),

            "icd10": self._normalize_icd(
                icd10
            ),

            "icd10_code": self._normalize_icd(
                icd10
            ),

            "procedure": self._normalize_procedure(
                procedure
            ),

            "clinical_necessity": (
                clinical_necessity
            ),
        }

    # ========================================================
    # EXTRACT PROCEDURE FROM PDF
    # ========================================================

    @staticmethod
    def _extract_procedure_from_text(
        text: str,
    ) -> str:

        if not text:
            return ""

        patterns = [

            r"(?im)^\s*procedure\s*:\s*(.+?)\s*$",

            r"(?im)^\s*recommended\s+procedure\s*:\s*(.+?)\s*$",

            r"(?im)^\s*procedure\s+performed\s*:\s*(.+?)\s*$",

            r"(?im)^\s*surgery\s*:\s*(.+?)\s*$",

            r"(?im)^\s*operation\s*:\s*(.+?)\s*$",

            r"(?im)^\s*treatment\s*:\s*(.+?)\s*$",
        ]

        for pattern in patterns:

            match = re.search(
                pattern,
                text,
            )

            if match:

                value = match.group(
                    1
                ).strip()

                if value:

                    return value

        # ----------------------------------------------------
        # Known procedure fallback
        # ----------------------------------------------------

        known_procedures = [

            "Laparoscopic Cholecystectomy",

            "Appendectomy",

            "Laparoscopic Appendectomy",
        ]

        lowered = text.lower()

        for procedure in known_procedures:

            if procedure.lower() in lowered:

                return procedure

        return ""

    # ========================================================
    # EXTRACT ICD FROM PDF
    # ========================================================

    @staticmethod
    def _extract_icd_from_text(
        text: str,
    ) -> str:

        if not text:
            return ""

        patterns = [

            r"(?im)^\s*icd[\s\-]*10(?:\s+code)?\s*:\s*([A-Z]\d{2}(?:\.\d{1,4})?)\s*$",

            r"(?im)^\s*icd10(?:\s+code)?\s*:\s*([A-Z]\d{2}(?:\.\d{1,4})?)\s*$",

            r"(?im)\bICD[\s\-]*10\s*[:\-]?\s*([A-Z]\d{2}(?:\.\d{1,4})?)\b",
        ]

        for pattern in patterns:

            match = re.search(
                pattern,
                text,
            )

            if match:

                return match.group(
                    1
                ).upper().strip()

        return ""

    # ========================================================
    # MERGE JSON + PDF CLINICAL DATA
    # ========================================================

    def _build_clinical_data(
        self,
        claim_json: dict[str, Any],
        combined_text: str,
    ) -> dict[str, Any]:

        structured = (
            self._extract_structured_clinical(
                claim_json
            )
        )

        # ----------------------------------------------------
        # PDF extraction
        # ----------------------------------------------------

        pdf_procedure = (
            self._extract_procedure_from_text(
                combined_text
            )
        )

        pdf_icd = (
            self._extract_icd_from_text(
                combined_text
            )
        )

        # ----------------------------------------------------
        # Canonical structured values
        # ----------------------------------------------------

        procedure = (
            structured.get(
                "procedure"
            )
            or pdf_procedure
        )

        icd10 = (
            structured.get(
                "icd10"
            )
            or pdf_icd
        )

        # ----------------------------------------------------
        # NEVER silently invent procedure
        # ----------------------------------------------------

        if not procedure:

            procedure = (
                "Unknown Procedure"
            )

        if not icd10:

            icd10 = ""

        structured[
            "procedure"
        ] = procedure

        structured[
            "icd10"
        ] = self._normalize_icd(
            icd10
        )

        structured[
            "icd10_code"
        ] = self._normalize_icd(
            icd10
        )

        # ----------------------------------------------------
        # Diagnostic metadata
        # ----------------------------------------------------

        structured[
            "_source"
        ] = {

            "procedure": (
                "claim.json"
                if structured.get(
                    "procedure"
                )
                and structured.get(
                    "procedure"
                ) != "Unknown Procedure"
                else "pdf"
            ),

            "icd10": (
                "claim.json"
                if structured.get(
                    "icd10"
                )
                else "pdf"
            ),
        }

        structured[
            "_pdf_extracted_procedure"
        ] = pdf_procedure

        structured[
            "_pdf_extracted_icd10"
        ] = pdf_icd

        return structured

    # ========================================================
    # INGEST DIRECTORY
    # ========================================================

    def ingest_directory(
        self,
        directory: str | Path,
    ) -> ClaimDocumentBundle:

        directory = Path(
            directory
        )

        if not directory.exists():

            raise FileNotFoundError(
                f"Claim directory does not exist: "
                f"{directory}"
            )

        files = sorted(
            directory.glob(
                "*.pdf"
            )
        )

        if not files:

            raise ValueError(
                f"No PDF files found in "
                f"{directory}"
            )

        # ----------------------------------------------------
        # Load structured claim dataset
        # ----------------------------------------------------

        claim_json = (
            self._load_claim_json(
                directory
            )
        )

        bundle = (
            ClaimDocumentBundle()
        )

        # ----------------------------------------------------
        # Process PDFs
        # ----------------------------------------------------

        for file_path in files:

            extracted = (
                self.extractor.extract(
                    file_path
                )
            )

            document_type = (
                self.classifier.classify(
                    extracted.full_text
                )
            )

            claim_document = (
                ClaimDocument(

                    file_name=(
                        extracted.file_name
                    ),

                    file_path=(
                        extracted.file_path
                    ),

                    document_type=(
                        document_type.value
                    ),

                    text=(
                        extracted.full_text
                    ),

                    extraction_method=(
                        extracted.extraction_method
                    ),
                )
            )

            bundle.documents.append(
                claim_document
            )

            bundle.document_types.append(
                document_type.value
            )

        # ----------------------------------------------------
        # Combined document text
        # ----------------------------------------------------

        bundle.combined_text = (
            "\n\n".join(

                (
                    f"DOCUMENT: "
                    f"{document.file_name}\n"

                    f"TYPE: "
                    f"{document.document_type}\n\n"

                    f"{document.text}"
                )

                for document
                in bundle.documents
            )
        )

        # ----------------------------------------------------
        # Structured clinical data
        # ----------------------------------------------------

        bundle.claim_json = (
            claim_json
        )

        bundle.clinical = (
            self._build_clinical_data(
                claim_json,
                bundle.combined_text,
            )
        )

        return bundle