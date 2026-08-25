from privacy.pii_redactor import (
    IndianPIIRedactor,
)


def test_indian_pii_redaction():

    text = """
    Patient Amit Kumar
    Aadhaar: 3847-1928-4829
    PAN: ABCDE1234F
    ABHA: 12-3456-7890-1234
    Phone: +91-9876543210
    IPD: IPD/2026/00129
    """

    redactor = IndianPIIRedactor()

    result = redactor.redact(text)

    assert (
        "3847-1928-4829"
        not in result.sanitized_text
    )

    assert (
        "ABCDE1234F"
        not in result.sanitized_text
    )

    assert (
        "9876543210"
        not in result.sanitized_text
    )

    assert (
        "IPD/2026/00129"
        not in result.sanitized_text
    )