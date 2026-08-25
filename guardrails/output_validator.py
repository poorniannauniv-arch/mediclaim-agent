from __future__ import annotations

from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)


ClaimStatus = Literal[
    "APPROVED",
    "PARTIAL_APPROVAL",
    "REJECTED",
    "QUERY_RAISED",
]

RiskLevel = Literal[
    "LOW",
    "MEDIUM",
    "HIGH",
]


class Deduction(BaseModel):

    category: str

    amount_inr: float = Field(
        ge=0
    )

    clause_reference: str

    description: str


class PEDWaitingPeriodCheck(BaseModel):

    ped_detected: str | None

    is_claim_related: bool

    waiting_period_status: str


class FraudRiskAssessment(BaseModel):

    risk_level: RiskLevel

    anomaly_flags: list[dict]


class ClaimDecision(BaseModel):

    claim_id: str

    patient_identifier_anonymized: str

    claim_status: ClaimStatus

    requested_amount_inr: float = Field(
        ge=0
    )

    approved_amount_inr: float = Field(
        ge=0
    )

    deductions: list[Deduction]

    ped_waiting_period_check: (
        PEDWaitingPeriodCheck
    )

    fraud_risk_assessment: (
        FraudRiskAssessment
    )

    guardrails_validation_status: str

    @field_validator(
        "approved_amount_inr"
    )
    @classmethod
    def approved_non_negative(
        cls,
        value: float,
    ):

        if value < 0:

            raise ValueError(
                "Approved amount cannot be negative."
            )

        return value

    @model_validator(
        mode="after"
    )
    def validate_financials(self):

        deduction_total = sum(
            item.amount_inr
            for item in self.deductions
        )

        expected = (
            self.requested_amount_inr
            - deduction_total
        )

        if expected < 0:

            expected = 0

        if abs(
            expected
            - self.approved_amount_inr
        ) > 0.01:

            raise ValueError(
                "Approved amount does not reconcile "
                "with requested amount and deductions."
            )

        return self