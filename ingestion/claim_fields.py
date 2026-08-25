from __future__ import annotations

import re
from typing import Any


class ClaimFieldExtractor:

    def extract(
        self,
        text: str,
    ) -> dict[str, Any]:

        result = {}

        # -----------------------------------------------------
        # CLAIM ID
        # -----------------------------------------------------

        claim_match = re.search(
            r"\bCLM[-\s]?\d{4}[-\s]?[A-Z]{2}[-\s]?\d+\b",
            text,
            re.IGNORECASE,
        )

        if claim_match:

            result[
                "claim_id"
            ] = claim_match.group(
                0
            ).replace(
                " ",
                "",
            )

        # -----------------------------------------------------
        # SUM INSURED
        # -----------------------------------------------------

        si_match = re.search(
            r"(?:sum insured|SI)"
            r"\s*[:\-]?\s*"
            r"(?:₹|INR)?\s*"
            r"([\d,]+(?:\.\d+)?)",
            text,
            re.IGNORECASE,
        )

        if si_match:

            result[
                "sum_insured_inr"
            ] = float(
                si_match.group(1).replace(
                    ",",
                    "",
                )
            )

        # -----------------------------------------------------
        # ROOM RENT
        # -----------------------------------------------------

        room_match = re.search(
            r"(?:room|room rent)"
            r".{0,40}?"
            r"(?:₹|INR)?\s*"
            r"([\d,]+(?:\.\d+)?)"
            r"\s*(?:/|per)?\s*day",
            text,
            re.IGNORECASE,
        )

        if room_match:

            result[
                "room_rate_per_day"
            ] = float(
                room_match.group(1).replace(
                    ",",
                    "",
                )
            )

        # -----------------------------------------------------
        # TOTAL BILL
        # -----------------------------------------------------

        total_match = re.search(
            r"(?:total bill|gross amount|"
            r"total amount|net amount)"
            r"\s*[:\-]?\s*"
            r"(?:₹|INR)?\s*"
            r"([\d,]+(?:\.\d+)?)",
            text,
            re.IGNORECASE,
        )

        if total_match:

            result[
                "total_amount_inr"
            ] = float(
                total_match.group(1).replace(
                    ",",
                    "",
                )
            )

        # -----------------------------------------------------
        # LENGTH OF STAY
        # -----------------------------------------------------

        los_match = re.search(
            r"(\d+)\s*(?:days?|day)"
            r"\s*(?:of)?\s*(?:stay|admission)",
            text,
            re.IGNORECASE,
        )

        if los_match:

            result[
                "length_of_stay_days"
            ] = int(
                los_match.group(1)
            )

        return result