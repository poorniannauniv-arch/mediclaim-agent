from __future__ import annotations

from enum import Enum


class DocumentType(str, Enum):

    DISCHARGE_SUMMARY = (
        "DISCHARGE_SUMMARY"
    )

    INVESTIGATION_REPORT = (
        "INVESTIGATION_REPORT"
    )

    HOSPITAL_BILL = (
        "HOSPITAL_BILL"
    )

    ESTIMATE = "ESTIMATE"

    PRESCRIPTION = (
        "PRESCRIPTION"
    )

    ADMISSION_NOTE = (
        "ADMISSION_NOTE"
    )

    UNKNOWN = "UNKNOWN"


class DocumentClassifier:

    KEYWORDS = {

        DocumentType.DISCHARGE_SUMMARY: [
            "discharge summary",
            "discharge diagnosis",
            "discharged",
            "hospital course",
            "final diagnosis",
        ],

        DocumentType.INVESTIGATION_REPORT: [
            "investigation report",
            "laboratory",
            "ultrasound",
            "ct scan",
            "mri",
            "blood investigation",
            "pathology",
        ],

        DocumentType.HOSPITAL_BILL: [
            "hospital bill",
            "invoice",
            "bill no",
            "gross amount",
            "net amount",
            "total amount",
            "item description",
            "quantity",
        ],

        DocumentType.ESTIMATE: [
            "estimate",
            "estimated cost",
            "estimated amount",
            "package estimate",
        ],

        DocumentType.PRESCRIPTION: [
            "prescription",
            "dosage",
            "tablet",
            "capsule",
            "doctor prescription",
        ],

        DocumentType.ADMISSION_NOTE: [
            "admission note",
            "admitted",
            "date of admission",
            "chief complaint",
        ],
    }

    def classify(
        self,
        text: str,
    ) -> DocumentType:

        normalized = (
            text.lower()
        )

        scores = {}

        for (
            document_type,
            keywords,
        ) in self.KEYWORDS.items():

            score = sum(
                1
                for keyword in keywords
                if keyword in normalized
            )

            scores[
                document_type
            ] = score

        if not scores:
            return DocumentType.UNKNOWN

        best_type = max(
            scores,
            key=scores.get,
        )

        if scores[
            best_type
        ] == 0:

            return DocumentType.UNKNOWN

        return best_type