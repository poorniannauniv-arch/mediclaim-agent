from __future__ import annotations

from enum import Enum
from typing import List

from pydantic import BaseModel, Field, field_validator


class ClaimStatus(str, Enum):
    APPROVED = "APPROVED"
    PARTIAL_APPROVAL = "PARTIAL_APPROVAL"
    REJECTED = "REJECTED"
    QUERY_RAISED = "QUERY_RAISED"


class FraudRisk(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Deduction(BaseModel):

    category: str

    amount_inr: float = Field(
        ge=0,
    )

    clause_reference: str

    description: str


class PEDCheck(BaseModel):

    ped_detected: str | None

    is_claim_related: bool

    waiting_period_status: str


class FraudAssessment(BaseModel):

    risk_level: FraudRisk

    anomaly_flags: List[str] = Field(
        default_factory=list,
    )


class ApprovedBreakdown(BaseModel):

    base_room: float = Field(ge=0)

    surgeon_fees: float = Field(ge=0)

    diagnostics: float = Field(ge=0)

    other_payable: float = Field(ge=0)

    consumables_deduction: float = Field(ge=0)

    room_rent_deduction: float = Field(ge=0)


class ClaimDecision(BaseModel):

    claim_id: str

    patient_identifier_anonymized: str

    claim_status: ClaimStatus

    requested_amount_inr: float = Field(
        ge=0,
    )

    approved_amount_inr: float = Field(
        ge=0,
    )

    approved_amount_breakdown: ApprovedBreakdown

    deductions: List[Deduction] = Field(
        default_factory=list,
    )

    ped_waiting_period_check: PEDCheck

    fraud_risk_assessment: FraudAssessment

    policy_clause_citations: List[str]

    guardrails_validation_status: str

    guardrail_errors: List[str] = Field(
        default_factory=list,
    )

    @field_validator(
        "approved_amount_inr",
    )
    @classmethod
    def validate_amount(cls, value):
        if value < 0:
            raise ValueError(
                "Approved amount cannot be negative."
            )
        return round(value, 2)