from __future__ import annotations

import re
from typing import Any


# ============================================================
# ICD-10 DEMO DATABASE
# ============================================================

ICD_DATABASE: dict[str, dict[str, Any]] = {

    "K80.00": {
        "description": (
            "Calculus of gallbladder "
            "without cholecystitis"
        ),
        "common_procedures": [
            "Laparoscopic Cholecystectomy",
        ],
    },

    "K80.0": {
        "description": (
            "Calculus of gallbladder "
            "with acute cholecystitis"
        ),
        "common_procedures": [
            "Laparoscopic Cholecystectomy",
        ],
    },

    "K35.80": {
        "description": (
            "Acute appendicitis"
        ),
        "common_procedures": [
            "Appendectomy",
        ],
    },

    "J18.9": {
        "description": "Pneumonia, unspecified organism",
        "common_procedures": [
            "Medical management"
        ],
    },

}


# ============================================================
# NORMALIZATION HELPERS
# ============================================================

def normalize_icd10(value: Any) -> str:
    """
    Normalize ICD-10 values extracted from JSON/PDF/OCR.

    Examples:

        K80.0
        K80.0
        k80.0
        K80.0
        K80.O

    are normalized into a predictable representation.
    """

    if value is None:
        return ""

    value = str(value).strip().upper()

    # Remove spaces
    value = re.sub(r"\s+", "", value)

    # OCR sometimes reads letter O instead of zero.
    # Only apply this to ICD-like strings.
    if re.match(r"^[A-Z]\d", value):
        value = value.replace("O", "0")

    return value


def normalize_procedure(value: Any) -> str:
    """
    Normalize procedure names coming from:
    - claim JSON
    - PDF extraction
    - OCR
    - synthetic dataset
    """

    if value is None:
        return ""

    value = str(value).strip().lower()

    # Normalize whitespace
    value = re.sub(r"\s+", " ", value)

    # Normalize punctuation
    value = value.replace("-", " ")
    value = value.replace("_", " ")

    # Remove repeated spaces
    value = re.sub(r"\s+", " ", value)

    return value.strip()


# ============================================================
# PROCEDURE ALIASES
# ============================================================

PROCEDURE_ALIASES = {

    "laparoscopic cholecystectomy":
        "laparoscopic cholecystectomy",

    "lap chole":
        "laparoscopic cholecystectomy",

    "lap cholecystectomy":
        "laparoscopic cholecystectomy",

    "laparoscopic gallbladder removal":
        "laparoscopic cholecystectomy",

    "laparoscopic removal of gallbladder":
        "laparoscopic cholecystectomy",

    "appendectomy":
        "appendectomy",

    "laparoscopic appendectomy":
        "appendectomy",
}


def canonical_procedure(value: Any) -> str:
    """
    Convert a procedure into a canonical procedure name.
    """

    normalized = normalize_procedure(value)

    return PROCEDURE_ALIASES.get(
        normalized,
        normalized,
    )


# ============================================================
# ICD ALIASES
# ============================================================

ICD_ALIASES = {

    # Gallbladder calculus / cholecystitis
    "K80.0": "K80.0",
    "K80.00": "K80.00",

    # Appendicitis
    "K35.80": "K35.80",
}


# ============================================================
# ICD LOOKUP
# ============================================================

def resolve_icd_record(
    icd10: Any,
) -> tuple[str, dict[str, Any] | None]:

    normalized = normalize_icd10(icd10)

    canonical = ICD_ALIASES.get(
        normalized,
        normalized,
    )

    record = ICD_DATABASE.get(
        canonical
    )

    return canonical, record


# ============================================================
# VALIDATION
# ============================================================

def validate_icd_procedure(
    icd10: str,
    procedure: str,
) -> dict[str, Any]:
    """
    Validate ICD-10 ↔ procedure relationship.

    IMPORTANT:
    This function is deterministic.

    It does NOT use an LLM.

    It does NOT automatically approve an unknown
    ICD/procedure relationship.
    """

    original_icd = icd10
    original_procedure = procedure

    normalized_icd, record = resolve_icd_record(
        icd10
    )

    normalized_procedure = normalize_procedure(
        procedure
    )

    canonical_procedure_name = canonical_procedure(
        procedure
    )

    # --------------------------------------------------------
    # UNKNOWN ICD
    # --------------------------------------------------------

    if not record:

        return {
            "valid": False,
            "reason": (
                "ICD code not present in demo database."
            ),
            "original_icd10": original_icd,
            "normalized_icd10": normalized_icd,
            "original_procedure": original_procedure,
            "normalized_procedure": normalized_procedure,
            "canonical_procedure": (
                canonical_procedure_name
            ),
            "expected_procedures": [],
        }

    # --------------------------------------------------------
    # EXPECTED PROCEDURES
    # --------------------------------------------------------

    expected_procedures = [
        canonical_procedure(item)
        for item in record[
            "common_procedures"
        ]
    ]

    # --------------------------------------------------------
    # MATCH
    # --------------------------------------------------------

    valid = (
        canonical_procedure_name
        in expected_procedures
    )

    # --------------------------------------------------------
    # SUCCESS
    # --------------------------------------------------------

    if valid:

        return {
            "valid": True,
            "reason": None,
            "original_icd10": original_icd,
            "normalized_icd10": normalized_icd,
            "original_procedure": original_procedure,
            "normalized_procedure": normalized_procedure,
            "canonical_procedure": (
                canonical_procedure_name
            ),
            "description": record[
                "description"
            ],
            "expected_procedures": (
                record["common_procedures"]
            ),
        }

    # --------------------------------------------------------
    # FAILURE
    # --------------------------------------------------------

    return {
        "valid": False,
        "reason": (
            "Procedure is not listed as a supported "
            "procedure for the supplied ICD-10 code."
        ),
        "original_icd10": original_icd,
        "normalized_icd10": normalized_icd,
        "original_procedure": original_procedure,
        "normalized_procedure": normalized_procedure,
        "canonical_procedure": (
            canonical_procedure_name
        ),
        "description": record[
            "description"
        ],
        "expected_procedures": (
            record["common_procedures"]
        ),
    }