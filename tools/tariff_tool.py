from __future__ import annotations

from typing import Any


TARIFF_MASTER = {

    "Laparoscopic Cholecystectomy": {
        "standard_tariff_inr": 30000,
        "expected_los_days": (
            2,
            4,
        ),
    },

    "Appendectomy": {
        "standard_tariff_inr": 25000,
        "expected_los_days": (
            2,
            4,
        ),
    },

    "Cataract Surgery": {
        "standard_tariff_inr": 20000,
        "expected_los_days": (
            1,
            2,
        ),
    },
}


def lookup_tariff(
    procedure: str,
) -> dict[str, Any]:

    return TARIFF_MASTER.get(
        procedure,
        {
            "standard_tariff_inr": None,
            "expected_los_days": None,
        },
    )