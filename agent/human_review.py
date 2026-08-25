from __future__ import annotations

from typing import Any


class HumanReviewRouter:

    CONFIDENCE_THRESHOLD = 0.70

    HIGH_RISK_LEVEL = "HIGH"

    def evaluate(
        self,
        decision: dict[str, Any],
    ) -> dict[str, Any]:

        confidence = float(
            decision.get(
                "adjudication_confidence",
                0.0,
            )
        )

        risk = (
            decision[
                "fraud_risk_assessment"
            ][
                "risk_level"
            ]
        )

        reasons = []

        if (
            confidence
            < self.CONFIDENCE_THRESHOLD
        ):

            reasons.append(
                "ADJUDICATION_CONFIDENCE_BELOW_70_PERCENT"
            )

        if risk == self.HIGH_RISK_LEVEL:

            reasons.append(
                "HIGH_FRAUD_RISK"
            )

        if reasons:

            return {
                "requires_human_review": True,
                "reasons": reasons,
            }

        return {
            "requires_human_review": False,
            "reasons": [],
        }