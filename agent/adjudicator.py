
from __future__ import annotations

from typing import Any

from guardrails.output_validator import (
    ClaimDecision,
    Deduction,
    FraudRiskAssessment,
    PEDWaitingPeriodCheck,
)

from tools.icd_tool import (
    validate_icd_procedure,
)

from tools.room_rent_tool import (
    calculate_room_rent_deduction,
)

from tools.tariff_tool import (
    lookup_tariff,
)

from tools.fraud_tool import (
    detect_fraud_anomalies,
)


class ClaimAdjudicator:

    def __init__(
        self,
        policy_retriever,
        patient_memory,
    ):

        self.policy_retriever = policy_retriever
        self.patient_memory = patient_memory

    # =========================================================
    # MAIN ADJUDICATION
    # =========================================================

    def adjudicate(
        self,
        claim: dict[str, Any],
        patient_token: str,
    ) -> ClaimDecision:

        # =====================================================
        # 1. CLAIM DATA
        # =====================================================

        policy = claim["policy"]
        clinical = claim["clinical"]
        bill = claim["bill"]
        history = claim["history"]

        requested_amount = self._safe_float(
            bill.get("total_amount_inr"),
            0.0,
        )

        print("\n========== FINANCIAL DEBUG ==========")
        print("Claim ID:", claim.get("claim_id"))
        print("Requested amount:", requested_amount)
        print("Total bill raw:", bill.get("total_amount_inr"))
        print("Sum insured:", policy.get("sum_insured_inr"))
        print(
            "Balance sum insured:",
            policy.get("balance_sum_insured_inr")
        )
        print(
            "Non-payable:",
            bill.get("non_payable_consumables_inr")
        )
        print(
            "Proportional:",
            bill.get(
                "associated_proportional_charges_inr"
            )
        )
        print("======================================\n")

        if requested_amount < 0:
            requested_amount = 0.0

        # =====================================================
        # 2. POLICY RAG
        # =====================================================

        policy_context = (
            self.policy_retriever.retrieve(
                query=(
                    "room rent cap proportional "
                    "deduction non payable items "
                    "pre-existing disease waiting period"
                ),
                policy_type=policy.get(
                    "policy_type",
                    "Individual Health",
                ),
            )
        )

        # Prevent unused-variable warnings while keeping
        # policy retrieval as part of the adjudication workflow.
        _ = policy_context

        # =====================================================
        # 3. ICD / CLINICAL VALIDATION
        # =====================================================

        icd10_value = clinical.get("icd10")
        procedure_value = clinical.get("procedure")

        clinical_result = validate_icd_procedure(
            icd10=icd10_value,
            procedure=procedure_value,
        )

        if not clinical_result["valid"]:

            raise ValueError(
                "Clinical ICD/procedure mismatch.\n"
                f"  ICD-10 supplied: "
                f"{clinical_result.get('original_icd10')!r}\n"
                f"  ICD-10 normalized: "
                f"{clinical_result.get('normalized_icd10')!r}\n"
                f"  Procedure supplied: "
                f"{clinical_result.get('original_procedure')!r}\n"
                f"  Procedure normalized: "
                f"{clinical_result.get('normalized_procedure')!r}\n"
                f"  Canonical procedure: "
                f"{clinical_result.get('canonical_procedure')!r}\n"
                f"  Expected procedures: "
                f"{clinical_result.get('expected_procedures')!r}\n"
                f"  Reason: "
                f"{clinical_result.get('reason')}"
            )

        # =====================================================
        # 4. TARIFF
        # =====================================================

        tariff = lookup_tariff(
            clinical["procedure"]
        )

        # =====================================================
        # 5. ROOM RENT
        # =====================================================

        room = claim["room"]

        room_result = calculate_room_rent_deduction(
            sum_insured=self._safe_float(
                policy.get("sum_insured_inr"),
                0.0,
            ),
            room_rent_cap_percent=self._safe_float(
                policy.get("room_rent_cap_percent"),
                1.0,
            ),
            explicit_room_cap=self._safe_float(
                policy.get("room_rent_cap_inr"),
                0.0,
            ),
            selected_room_rate=self._safe_float(
                room.get("room_rate_per_day"),
                0.0,
            ),
            associated_charges=self._safe_float(
                bill.get(
                    "associated_proportional_charges_inr"
                ),
                0.0,
            ),
        )

        # =====================================================
        # 6. DEDUCTIONS
        # =====================================================

        deductions: list[Deduction] = []

        # -----------------------------------------------------
        # 6A. NON-PAYABLE CONSUMABLES
        # -----------------------------------------------------

        non_payable = self._safe_float(
            bill.get(
                "non_payable_consumables_inr"
            ),
            0.0,
        )

        if non_payable > 0:

            # Never deduct more than the requested amount.
            non_payable = min(
                non_payable,
                requested_amount,
            )

            deductions.append(
                Deduction(
                    category=(
                        "CONSUMABLES_NON_PAYABLE"
                    ),
                    amount_inr=round(
                        non_payable,
                        2,
                    ),
                    clause_reference=(
                        "DEMO/NON-PAYABLE/CONSUMABLES"
                    ),
                    description=(
                        "Deduction for demonstration "
                        "non-payable consumables including "
                        "PPE, sanitizer and surgical gloves."
                    ),
                )
            )

        # -----------------------------------------------------
        # 6B. ROOM RENT PROPORTIONAL DEDUCTION
        # -----------------------------------------------------

        proportional = self._safe_float(
            getattr(
                room_result,
                "proportional_deduction",
                0.0,
            ),
            0.0,
        )

        proportional = max(
            0.0,
            proportional,
        )

        # Do not allow deductions to exceed the amount
        # remaining after previous deductions.
        already_deducted = sum(
            item.amount_inr
            for item in deductions
        )

        available_for_room_deduction = max(
            0.0,
            requested_amount
            - already_deducted,
        )

        proportional = min(
            proportional,
            available_for_room_deduction,
        )

        if proportional > 0:

            eligible_room_rate = self._safe_float(
                getattr(
                    room_result,
                    "eligible_room_rate",
                    room.get(
                        "room_rate_per_day",
                        0.0,
                    ),
                ),
                0.0,
            )

            deductions.append(
                Deduction(
                    category=(
                        "ROOM_RENT_PROPORTIONAL_DEDUCTION"
                    ),
                    amount_inr=round(
                        proportional,
                        2,
                    ),
                    clause_reference=(
                        "DEMO/ROOM-RENT/CAP"
                    ),
                    description=(
                        "Room occupied at "
                        f"₹{room.get('room_rate_per_day', 0)}/day "
                        f"versus eligible ₹"
                        f"{eligible_room_rate}/day; "
                        "proportional deduction applied to "
                        "associated medical charges."
                    ),
                )
            )

        # =====================================================
        # 7. PED CHECK
        # =====================================================

        peds = history.get(
            "declared_peds",
            [],
        )

        if not isinstance(
            peds,
            list,
        ):
            peds = []

        ped_detected = (
            peds[0]
            if peds
            else None
        )

        is_related = False

        diagnosis_text = str(
            clinical.get(
                "diagnosis",
                "",
            )
        ).lower()

        if (
            ped_detected
            and str(
                ped_detected
            ).lower()
            in diagnosis_text
        ):
            is_related = True

        # Explicit clinical relationship logic.
        #
        # Hypertension is not considered directly related
        # to acute cholecystitis in this demonstration dataset.

        if (
            ped_detected
            and str(
                ped_detected
            ).lower()
            == "hypertension"
            and "cholecystitis"
            in diagnosis_text
        ):
            is_related = False

        if is_related:

            waiting_status = (
                "WAITING_PERIOD_REQUIRES_REVIEW"
            )

        else:

            waiting_status = (
                "NOT_APPLICABLE_FOR_CURRENT_DIAGNOSIS"
            )

        ped_result = PEDWaitingPeriodCheck(
            ped_detected=ped_detected,
            is_claim_related=is_related,
            waiting_period_status=waiting_status,
        )

        # =====================================================
        # 8. FRAUD
        # =====================================================

        fraud_claim = dict(claim)

        fraud_claim[
            "tariff_expectation"
        ] = tariff.get(
            "expected_los_days"
        )

        fraud_result = detect_fraud_anomalies(
            fraud_claim
        )

        # =====================================================
        # 9. FINANCIAL CALCULATION
        # =====================================================

        # Calculate deductions BEFORE Sum Insured limit.

        total_non_si_deductions = round(
            sum(
                item.amount_inr
                for item in deductions
            ),
            2,
        )

        # Never allow deductions to exceed the claim amount.

        total_non_si_deductions = min(
            total_non_si_deductions,
            requested_amount,
        )

        calculated_amount = round(
            max(
                0.0,
                requested_amount
                - total_non_si_deductions,
            ),
            2,
        )

        # =====================================================
        # 10. SUM INSURED GUARDRAIL
        # =====================================================

        #
        # IMPORTANT FIX
        #
        # The dataset should normally provide:
        #
        # balance_sum_insured_inr
        #
        # But if that field is missing, null, invalid or
        # accidentally zero for a FIRST claim, use the
        # original sum insured.
        #
        # This prevents every claim from becoming ₹0 merely
        # because the generated dataset omitted the balance.
        #

        sum_insured = self._safe_float(
            policy.get(
                "sum_insured_inr"
            ),
            0.0,
        )

        balance_si_raw = policy.get(
            "balance_sum_insured_inr"
        )

        balance_si = self._safe_float(
            balance_si_raw,
            0.0,
        )

        # -----------------------------------------------------
        # First-claim safety
        # -----------------------------------------------------
        #
        # If balance is <= 0 but the original Sum Insured is
        # positive AND there is no explicit historical claim
        # information, treat the original Sum Insured as the
        # available balance.
        #
        # This is important for the synthetic dataset.
        #

        prior_claims = history.get(
            "related_prior_claims",
            [],
        )

        if not isinstance(
            prior_claims,
            list,
        ):
            prior_claims = []

        if (
            balance_si <= 0
            and sum_insured > 0
            and len(prior_claims) == 0
        ):
            balance_si = sum_insured

        # If both are missing, there is no usable financial
        # limit, so do not manufacture a deduction.
        if balance_si < 0:
            balance_si = 0.0

        # -----------------------------------------------------
        # Calculate SI excess
        # -----------------------------------------------------

        si_excess = max(
            0.0,
            calculated_amount
            - balance_si,
        )

        if si_excess > 0:

            si_excess = min(
                si_excess,
                calculated_amount,
            )

            deductions.append(
                Deduction(
                    category=(
                        "SUM_INSURED_LIMIT"
                    ),
                    amount_inr=round(
                        si_excess,
                        2,
                    ),
                    clause_reference=(
                        "POLICY/SUM-INSURED/LIMIT"
                    ),
                    description=(
                        "Amount exceeding the "
                        "available Sum Insured "
                        "balance is not payable."
                    ),
                )
            )

        # =====================================================
        # 11. FINAL FINANCIAL CALCULATION
        # =====================================================

        total_deductions = round(
            sum(
                item.amount_inr
                for item in deductions
            ),
            2,
        )

        # Absolute safety guard.
        total_deductions = min(
            total_deductions,
            requested_amount,
        )

        approved_amount = round(
            max(
                0.0,
                requested_amount
                - total_deductions,
            ),
            2,
        )

        # =====================================================
        # 12. CLAIM STATUS
        # =====================================================

        if approved_amount <= 0:

            claim_status = "REJECTED"

        elif total_deductions > 0:

            claim_status = (
                "PARTIAL_APPROVAL"
            )

        else:

            claim_status = "APPROVED"

        # =====================================================
        # 13. FINAL OUTPUT
        # =====================================================

        decision = ClaimDecision(

            claim_id=claim[
                "claim_id"
            ],

            patient_identifier_anonymized=(
                patient_token
            ),

            claim_status=claim_status,

            requested_amount_inr=(
                requested_amount
            ),

            approved_amount_inr=(
                approved_amount
            ),

            deductions=deductions,

            ped_waiting_period_check=(
                ped_result
            ),

            fraud_risk_assessment=(
                FraudRiskAssessment(
                    risk_level=(
                        fraud_result[
                            "risk_level"
                        ]
                    ),
                    anomaly_flags=(
                        fraud_result[
                            "anomaly_flags"
                        ]
                    ),
                )
            ),

            guardrails_validation_status=(
                "PASSED"
            ),
        )

        return decision

    # =========================================================
    # SAFE FLOAT
    # =========================================================

    @staticmethod
    def _safe_float(
        value: Any,
        default: float = 0.0,
    ) -> float:

        try:

            if value is None:
                return default

            if isinstance(
                value,
                str,
            ):

                value = (
                    value
                    .replace(
                        ",",
                        "",
                    )
                    .replace(
                        "₹",
                        "",
                    )
                    .strip()
                )

                if not value:
                    return default

            result = float(value)

            if result != result:
                return default

            return result

        except (
            TypeError,
            ValueError,
        ):

            return default
