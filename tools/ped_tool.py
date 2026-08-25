from __future__ import annotations


PED_RELATIONSHIP_MAP = {

    "hypertension": {

        "related_diagnoses": [
            "hypertensive crisis",
            "hypertensive heart disease",
            "hypertensive nephropathy",
            "hypertensive retinopathy",
        ],

        "unrelated_examples": [
            "acute cholecystitis",
            "appendicitis",
            "fracture",
            "cataract",
        ],
    },

    "diabetes": {

        "related_diagnoses": [
            "diabetic nephropathy",
            "diabetic retinopathy",
            "diabetic neuropathy",
            "hyperglycemia",
        ],

        "unrelated_examples": [
            "acute cholecystitis",
            "fracture",
            "appendicitis",
        ],
    },
}


def evaluate_ped_relationship(
    ped: str | None,
    diagnosis: str,
) -> dict:

    if not ped:

        return {
            "ped_detected": None,
            "is_claim_related": False,
            "confidence": 1.0,
            "status": "NO_PED",
        }

    ped_key = ped.lower()

    diagnosis_key = (
        diagnosis.lower()
    )

    mapping = (
        PED_RELATIONSHIP_MAP.get(
            ped_key
        )
    )

    if not mapping:

        return {
            "ped_detected": ped,
            "is_claim_related": False,
            "confidence": 0.5,
            "status": (
                "MANUAL_CLINICAL_REVIEW_REQUIRED"
            ),
        }

    for related in (
        mapping["related_diagnoses"]
    ):

        if related in diagnosis_key:

            return {
                "ped_detected": ped,
                "is_claim_related": True,
                "confidence": 0.9,
                "status": "RELATED",
            }

    for unrelated in (
        mapping["unrelated_examples"]
    ):

        if unrelated in diagnosis_key:

            return {
                "ped_detected": ped,
                "is_claim_related": False,
                "confidence": 0.9,
                "status": "NOT_RELATED",
            }

    return {
        "ped_detected": ped,
        "is_claim_related": False,
        "confidence": 0.5,
        "status": (
            "MANUAL_CLINICAL_REVIEW_REQUIRED"
        ),
    }