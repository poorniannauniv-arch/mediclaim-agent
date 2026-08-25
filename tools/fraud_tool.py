from __future__ import annotations

from datetime import datetime
from typing import Any


def detect_fraud_anomalies(
    claim: dict[str, Any],
) -> dict[str, Any]:

    flags = []

    bill = claim["bill"]

    clinical = claim["clinical"]

    documents = claim["documents"]

    # ---------------------------------------------------------
    # UNBUNDLING
    # ---------------------------------------------------------

    bill_text = (
        documents.get(
            "bill_text",
            "",
        )
        .lower()
    )

    unbundling_terms = [
        "surgical tray",
        "instrument usage",
        "procedure kit",
        "laparoscopic kit",
    ]

    for term in unbundling_terms:

        if term in bill_text:

            flags.append(
                {
                    "type": "UNBUNDLING",
                    "severity": "MEDIUM",
                    "description": (
                        "Potential separately billed "
                        f"procedure component: {term}"
                    ),
                }
            )

    # ---------------------------------------------------------
    # TIMELINE
    # ---------------------------------------------------------

    admission_date = claim.get(
        "admission_date"
    )

    lab_date = claim.get(
        "lab_date"
    )

    if admission_date and lab_date:

        try:

            admission = datetime.fromisoformat(
                admission_date
            )

            lab = datetime.fromisoformat(
                lab_date
            )

            if lab < admission:

                if not claim.get(
                    "opd_conversion",
                    False,
                ):

                    flags.append(
                        {
                            "type": "TIMELINE_MISMATCH",
                            "severity": "HIGH",
                            "description": (
                                "Diagnostic test appears "
                                "to precede admission "
                                "without OPD conversion."
                            ),
                        }
                    )

        except ValueError:

            flags.append(
                {
                    "type": "INVALID_DATE",
                    "severity": "MEDIUM",
                    "description": (
                        "Claim contains an invalid date."
                    ),
                }
            )

    # ---------------------------------------------------------
    # LENGTH OF STAY
    # ---------------------------------------------------------

    tariff = claim.get(
        "tariff_expectation"
    )

    if tariff:

        expected_min, expected_max = (
            tariff
        )

        los = clinical[
            "length_of_stay_days"
        ]

        if los > expected_max + 3:

            flags.append(
                {
                    "type": "EXCESSIVE_LOS",
                    "severity": "MEDIUM",
                    "description": (
                        "Length of stay materially exceeds "
                        "the demonstration tariff expectation."
                    ),
                }
            )

    risk_level = "LOW"

    severities = {
        flag["severity"]
        for flag in flags
    }

    if "HIGH" in severities:

        risk_level = "HIGH"

    elif "MEDIUM" in severities:

        risk_level = "MEDIUM"

    return {
        "risk_level": risk_level,
        "anomaly_flags": flags,
    }