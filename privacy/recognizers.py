from __future__ import annotations

from presidio_analyzer import (
    Pattern,
    PatternRecognizer,
)


class AadhaarRecognizer(PatternRecognizer):
    """
    Recognizes Indian Aadhaar numbers.

    Supports:
        3847-1928-4829
        384719284829
        XXXX-XXXX-4829
    """

    def __init__(self):
        patterns = [
            Pattern(
                name="aadhaar_hyphenated",
                regex=r"\b\d{4}[-\s]\d{4}[-\s]\d{4}\b",
                score=0.95,
            ),
            Pattern(
                name="aadhaar_continuous",
                regex=r"\b\d{12}\b",
                score=0.90,
            ),
            Pattern(
                name="aadhaar_masked",
                regex=r"\bX{4}[-\s]X{4}[-\s]\d{4}\b",
                score=0.95,
            ),
        ]

        super().__init__(
            supported_entity="IN_AADHAAR",
            patterns=patterns,
        )


class PANRecognizer(PatternRecognizer):
    """
    Indian PAN:
        ABCDE1234F
    """

    def __init__(self):
        patterns = [
            Pattern(
                name="pan",
                regex=r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
                score=0.95,
            )
        ]

        super().__init__(
            supported_entity="IN_PAN",
            patterns=patterns,
        )


class ABHARecognizer(PatternRecognizer):
    """
    ABHA / Health ID patterns.

    Common formats include:
        12-3456-7890-1234
        12345678901234
    """

    def __init__(self):
        patterns = [
            Pattern(
                name="abha_hyphenated",
                regex=r"\b\d{2}[-\s]\d{4}[-\s]\d{4}[-\s]\d{4}\b",
                score=0.90,
            ),
            Pattern(
                name="abha_continuous",
                regex=r"\b\d{14}\b",
                score=0.80,
            ),
        ]

        super().__init__(
            supported_entity="IN_ABHA_ID",
            patterns=patterns,
        )


class IndianPhoneRecognizer(PatternRecognizer):
    """
    Indian mobile phone numbers.

    Supports:
        9876543210
        +91 9876543210
        +91-9876543210
    """

    def __init__(self):
        patterns = [
            Pattern(
                name="indian_mobile",
                regex=r"(?<!\d)(?:\+91[-\s]?)?[6-9]\d{9}(?!\d)",
                score=0.90,
            )
        ]

        super().__init__(
            supported_entity="IN_PHONE",
            patterns=patterns,
        )


class HospitalIPDRecognizer(PatternRecognizer):
    """
    Hospital IPD / Registration numbers.

    Examples:
        IPD/2026/00129
        REG-2026-00991
        UHID-CHN-88221
    """

    def __init__(self):
        patterns = [
            Pattern(
                name="ipd_number",
                regex=r"\bIPD[-/:A-Z0-9]+\b",
                score=0.90,
            ),
            Pattern(
                name="registration_number",
                regex=r"\b(?:REG|UHID)[-/A-Z0-9]+\b",
                score=0.90,
            ),
        ]

        super().__init__(
            supported_entity="HOSPITAL_REGISTRATION_ID",
            patterns=patterns,
        )