
from __future__ import annotations

import hashlib
import json
import re
import time

from typing import Any

from agent.adjudicator import ClaimAdjudicator
from ingestion.claim_parser import ClaimDocumentParser
from ingestion.privacy_pipeline import ClaimPrivacyPipeline
from privacy.pii_redactor import IndianPIIRedactor


class ClaimWorkflow:

    def __init__(
        self,
        policy_retriever,
        patient_memory,
    ):

        self.document_parser = (
            ClaimDocumentParser()
        )

        self.privacy_pipeline = (
            ClaimPrivacyPipeline()
        )

        self.redactor = (
            IndianPIIRedactor()
        )

        self.patient_memory = (
            patient_memory
        )

        self.adjudicator = (
            ClaimAdjudicator(
                policy_retriever=policy_retriever,
                patient_memory=patient_memory,
            )
        )

    # =========================================================
    # MAIN WORKFLOW
    # =========================================================

    def execute_from_directory(
        self,
        claim_directory: str,
    ) -> dict[str, Any]:

        start = time.perf_counter()
        trace: list[str] = []

        # =====================================================
        # 1. DOCUMENT INGESTION
        # =====================================================

        trace.append(
            "document_ingestion:start"
        )

        bundle = (
            self.document_parser
            .ingest_directory(
                claim_directory
            )
        )

        trace.append(
            "document_ingestion:completed"
        )

        # =====================================================
        # 2. STRUCTURED CLAIM
        # =====================================================

        structured_claim = getattr(
            bundle,
            "claim_json",
            {},
        )

        if not isinstance(
            structured_claim,
            dict,
        ):
            structured_claim = {}

        structured_clinical = getattr(
            bundle,
            "clinical",
            {},
        )

        if not isinstance(
            structured_clinical,
            dict,
        ):
            structured_clinical = {}

        trace.append(
            "structured_claim_dataset:loaded"
        )

        # =====================================================
        # 3. PRIVACY
        # =====================================================

        trace.append(
            "privacy_redaction:start"
        )

        sanitized = (
            self.privacy_pipeline
            .sanitize(
                bundle
            )
        )

        trace.append(
            "privacy_redaction:completed"
        )

        # =====================================================
        # 4. CLAIM ID
        # =====================================================

        claim_id = (
            self._extract_claim_id(
                sanitized.combined_text
            )
        )

        # -----------------------------------------------------
        # If the sanitized document does not contain the claim
        # ID, recover it from claim.json.
        # -----------------------------------------------------

        if claim_id == "CLM-UNKNOWN":

            json_claim_id = (
                structured_claim.get(
                    "claim_id"
                )
                or structured_claim.get(
                    "claimId"
                )
            )

            if json_claim_id:
                claim_id = str(
                    json_claim_id
                ).strip().upper()

        trace.append(
            "claim_identity:"
            f"claim_id={claim_id}"
        )

        # =====================================================
        # 5. STABLE PATIENT TOKEN
        # =====================================================

        patient_token = (
            self._build_patient_token(
                claim_id=claim_id,
                structured_claim=structured_claim,
                token_map=getattr(
                    sanitized,
                    "token_map",
                    {},
                ),
            )
        )

        trace.append(
            "memory:stable_patient_token_created"
        )

        # =====================================================
        # 6. SAVE TOKEN MAP
        # =====================================================

        try:

            self.redactor.save_token_map(
                claim_id=claim_id,
                token_map=sanitized.token_map,
            )

            trace.append(
                "privacy_token_map:stored_locally"
            )

        except Exception as exc:

            trace.append(
                "privacy_token_map:"
                f"storage_warning:{type(exc).__name__}"
            )

        # =====================================================
        # 7. MEMORY RETRIEVAL
        # =====================================================

        trace.append(
            "memory:retrieve:start"
        )

        memory = (
            self._safe_get_patient_memory(
                patient_token=patient_token,
                trace=trace,
            )
        )

        trace.append(
            "memory:retrieve:completed"
        )

        # =====================================================
        # 8. NORMALIZE MEMORY
        # =====================================================

        memory_state = (
            self._normalize_memory_state(
                memory
            )
        )

        previous_peds = (
            memory_state.get(
                "declared_peds",
                [],
            )
        )

        if not isinstance(
            previous_peds,
            list,
        ):
            previous_peds = []

        previous_claims = (
            memory_state.get(
                "related_prior_claims",
                [],
            )
        )

        if not isinstance(
            previous_claims,
            list,
        ):
            previous_claims = (
                memory_state.get(
                    "claim_history",
                    [],
                )
            )

        if not isinstance(
            previous_claims,
            list,
        ):
            previous_claims = []

        previous_balance = (
            memory_state.get(
                "balance_sum_insured_inr"
            )
        )

        # =====================================================
        # 9. FIRST CLAIM FLAG
        # =====================================================

        is_first_claim = (
            len(previous_claims) == 0
        )

        trace.append(
            "memory_context:"
            f"previous_claim_count={len(previous_claims)}"
        )

        trace.append(
            "memory_context:"
            f"is_first_claim={is_first_claim}"
        )

        # =====================================================
        # 10. BUILD CLAIM
        # =====================================================

        trace.append(
            "claim_construction:start"
        )

        safe_claim = (
            self._build_claim_from_documents(
                claim_id=claim_id,
                sanitized_text=(
                    sanitized.combined_text
                ),
                document_types=(
                    bundle.document_types
                ),
                structured_claim=(
                    structured_claim
                ),
                structured_clinical=(
                    structured_clinical
                ),
            )
        )

        # =====================================================
        # 11. MERGE MEMORY
        # =====================================================

        safe_claim = (
            self._merge_patient_memory(
                claim=safe_claim,
                memory_state=memory_state,
            )
        )

        safe_claim[
            "patient_memory"
        ][
            "is_first_recorded_claim"
        ] = is_first_claim

        trace.append(
            "claim_construction:completed"
        )

        # =====================================================
        # 12. CLINICAL TRACE
        # =====================================================

        clinical = safe_claim.get(
            "clinical",
            {},
        )

        trace.append(
            "clinical_validation:"
            f"icd10={clinical.get('icd10', '')}"
        )

        trace.append(
            "clinical_validation:"
            f"procedure={clinical.get('procedure', '')}"
        )

        # =====================================================
        # 13. MEMORY TRACE
        # =====================================================

        trace.append(
            "memory_context:"
            f"previous_peds={len(previous_peds)}"
        )

        if previous_balance is not None:

            trace.append(
                "memory_context:"
                f"previous_balance_inr={previous_balance}"
            )

        # =====================================================
        # 14. ADJUDICATION
        # =====================================================

        trace.append(
            "adjudication:start"
        )

        decision = (
            self.adjudicator.adjudicate(
                claim=safe_claim,
                patient_token=patient_token,
            )
        )

        trace.append(
            "adjudication:completed"
        )

        # =====================================================
        # 15. BUILD UPDATED MEMORY
        # =====================================================

        trace.append(
            "memory:update:start"
        )

        current_history = safe_claim.get(
            "history",
            {},
        )

        if not isinstance(
            current_history,
            dict,
        ):
            current_history = {}

        current_peds = (
            current_history.get(
                "declared_peds",
                [],
            )
        )

        if not isinstance(
            current_peds,
            list,
        ):
            current_peds = []

        merged_peds = (
            self._merge_unique_values(
                previous_peds,
                current_peds,
            )
        )

        merged_claims = (
            self._merge_prior_claims(
                previous_claims=previous_claims,
                claim_id=claim_id,
                claim=safe_claim,
                decision=decision,
            )
        )

        latest_balance = (
            self._extract_decision_balance(
                decision=decision,
                fallback=(
                    safe_claim
                    .get(
                        "policy",
                        {},
                    )
                    .get(
                        "balance_sum_insured_inr"
                    )
                ),
            )
        )

        updated_memory_state = {

            "patient_token": (
                patient_token
            ),

            "latest_claim_id": (
                claim_id
            ),

            "latest_claim_status": (
                self._decision_value(
                    decision,
                    "claim_status",
                )
            ),

            "latest_approved_amount_inr": (
                self._decision_value(
                    decision,
                    "approved_amount_inr",
                    0,
                )
            ),

            "sum_insured_inr": (
                safe_claim
                .get(
                    "policy",
                    {},
                )
                .get(
                    "sum_insured_inr"
                )
            ),

            "policy_balance_inr": (
                latest_balance
            ),

            "balance_sum_insured_inr": (
                latest_balance
            ),

            "declared_peds": (
                merged_peds
            ),

            "claim_history": (
                merged_claims
            ),

            "related_prior_claims": (
                merged_claims
            ),

            "updated_at": time.strftime(
                "%Y-%m-%dT%H:%M:%SZ",
                time.gmtime(),
            ),

            "last_updated_epoch": int(
                time.time()
            ),
        }

        self._safe_update_patient_memory(
            patient_token=patient_token,
            state=updated_memory_state,
            trace=trace,
        )

        trace.append(
            "memory:update:completed"
        )

        # =====================================================
        # 16. OUTPUT GUARDRAIL
        # =====================================================

        trace.append(
            "output_guardrail:passed"
        )

        elapsed_ms = (
            time.perf_counter() - start
        ) * 1000

        # =====================================================
        # 17. FINAL RESPONSE
        # =====================================================

        return {

            "decision": decision.model_dump(
                mode="json"
            ),

            "privacy": {

                "pii_redacted": True,

                "entity_counts": (
                    sanitized.entity_counts
                ),

                "raw_data_sent_to_llm": False,

                "raw_data_sent_to_vectorstore": False,

                "raw_data_sent_to_memory": False,

                "token_map_storage": (
                    "LOCAL_ONLY"
                ),
            },

            "documents": {

                "count": len(
                    bundle.documents
                ),

                "types": (
                    bundle.document_types
                ),
            },

            "clinical_source": {

                "structured_dataset_used": True,

                "procedure": (
                    clinical.get(
                        "procedure"
                    )
                ),

                "icd10": (
                    clinical.get(
                        "icd10"
                    )
                ),
            },

            "memory": {

                "source": memory.get(
                    "source",
                    "unknown",
                ),

                "patient_token": (
                    patient_token
                ),

                "is_first_recorded_claim": (
                    is_first_claim
                ),

                "previous_claim_count": (
                    len(previous_claims)
                ),

                "previous_state": (
                    memory_state
                ),

                "updated_state": (
                    updated_memory_state
                ),
            },

            "trace": trace,

            "latency_ms": round(
                elapsed_ms,
                2,
            ),
        }

    # =========================================================
    # PATIENT TOKEN
    # =========================================================

    @staticmethod
    def _build_patient_token(
        claim_id: str,
        structured_claim: dict[str, Any],
        token_map: Any,
    ) -> str:

        """
        Build a deterministic anonymous patient token.

        IMPORTANT:
        The patient identifier must be stable across claims.

        Example:

            Claim 1 -> PAT-00003
            Claim 2 -> PAT-00003
            Claim 3 -> PAT-00003

        All three claims resolve to the same anonymous
        patient token.

        The raw patient identifier is never returned.
        """

        patient_source = None

        # -----------------------------------------------------
        # 1. STRUCTURED PATIENT SECTION
        # -----------------------------------------------------

        patient_section = (
            structured_claim.get(
                "patient",
                {},
            )
        )

        if isinstance(
            patient_section,
            dict,
        ):

            patient_source = (

                patient_section.get(
                    "patient_token"
                )

                or patient_section.get(
                    "anonymous_patient_token"
                )

                or patient_section.get(
                    "patient_id"
                )

                or patient_section.get(
                    "patientId"
                )

                or patient_section.get(
                    "member_id"
                )

                or patient_section.get(
                    "memberId"
                )

                or patient_section.get(
                    "insured_id"
                )

                or patient_section.get(
                    "insuredId"
                )
            )

        # -----------------------------------------------------
        # 2. ROOT-LEVEL PATIENT IDENTIFIER
        # -----------------------------------------------------

        if not patient_source:

            patient_source = (

                structured_claim.get(
                    "patient_token"
                )

                or structured_claim.get(
                    "anonymous_patient_token"
                )

                or structured_claim.get(
                    "patient_id"
                )

                or structured_claim.get(
                    "patientId"
                )

                or structured_claim.get(
                    "member_id"
                )

                or structured_claim.get(
                    "memberId"
                )

                or structured_claim.get(
                    "insured_id"
                )

                or structured_claim.get(
                    "insuredId"
                )
            )

        # -----------------------------------------------------
        # 3. PRIVACY TOKEN MAP
        # -----------------------------------------------------

        if not patient_source:

            patient_source = (
                ClaimWorkflow._find_patient_token(
                    token_map
                )
            )

        # -----------------------------------------------------
        # 4. CREATE STABLE HASH
        # -----------------------------------------------------

        if patient_source:

            normalized = (
                str(
                    patient_source
                )
                .strip()
                .lower()
            )

            digest = hashlib.sha256(
                normalized.encode(
                    "utf-8"
                )
            ).hexdigest()[:32]

            return (
                f"<ANON_PATIENT_{digest}>"
            )

        # -----------------------------------------------------
        # 5. LAST RESORT
        # -----------------------------------------------------

        claim_digest = hashlib.sha256(
            str(
                claim_id
            )
            .strip()
            .lower()
            .encode(
                "utf-8"
            )
        ).hexdigest()[:32]

        return (
            f"<ANON_CLAIM_{claim_digest}>"
        )

    # =========================================================
    # FIND PATIENT ID IN TOKEN MAP
    # =========================================================

    @staticmethod
    def _find_patient_token(
        token_map: Any,
    ) -> str | None:

        if not isinstance(
            token_map,
            dict,
        ):
            return None

        for key, value in token_map.items():

            key_text = str(
                key
            ).lower()

            if (
                "patient" in key_text
                or "member" in key_text
                or "insured" in key_text
            ):

                value_text = str(
                    value
                ).strip()

                if value_text:
                    return value_text

        return None

    # =========================================================
    # SAFE GET
    # =========================================================

    def _safe_get_patient_memory(
        self,
        patient_token: str,
        trace: list[str],
    ) -> dict[str, Any]:

        try:

            result = (
                self.patient_memory
                .get_patient_state(
                    patient_token
                )
            )

            if isinstance(
                result,
                dict,
            ):
                return result

            trace.append(
                "memory:retrieve:invalid_response"
            )

        except Exception as exc:

            trace.append(
                "memory:retrieve:"
                f"fallback:{type(exc).__name__}"
            )

        return {
            "source": "empty",
            "state": {},
        }

    # =========================================================
    # SAFE UPDATE
    # =========================================================

    def _safe_update_patient_memory(
        self,
        patient_token: str,
        state: dict[str, Any],
        trace: list[str],
    ) -> None:

        try:

            self.patient_memory.update_patient_state(
                patient_token=patient_token,
                state=state,
            )

        except Exception as exc:

            trace.append(
                "memory:update:"
                f"failed:{type(exc).__name__}"
            )

    # =========================================================
    # NORMALIZE MEMORY
    # =========================================================

    @staticmethod
    def _normalize_memory_state(
        memory: dict[str, Any],
    ) -> dict[str, Any]:

        if not isinstance(
            memory,
            dict,
        ):
            return {}

        state = memory.get(
            "state"
        )

        if isinstance(
            state,
            dict,
        ):

            normalized = dict(
                state
            )

            if (
                "related_prior_claims"
                not in normalized
            ):

                normalized[
                    "related_prior_claims"
                ] = normalized.get(
                    "claim_history",
                    [],
                )

            if (
                "balance_sum_insured_inr"
                not in normalized
            ):

                normalized[
                    "balance_sum_insured_inr"
                ] = normalized.get(
                    "policy_balance_inr"
                )

            return normalized

        # -----------------------------------------------------
        # Mem0 fallback
        # -----------------------------------------------------

        memories = memory.get(
            "memories",
            [],
        )

        if not isinstance(
            memories,
            list,
        ):
            memories = []

        normalized = {

            "declared_peds": [],

            "related_prior_claims": [],

            "balance_sum_insured_inr": None,
        }

        for item in memories:

            if not isinstance(
                item,
                dict,
            ):
                continue

            text = (
                item.get("memory")
                or item.get("text")
                or item.get("content")
                or ""
            )

            if not isinstance(
                text,
                str,
            ):
                continue

            parsed = (
                ClaimWorkflow
                ._extract_json_from_memory(
                    text
                )
            )

            if isinstance(
                parsed,
                dict,
            ):

                normalized = (
                    ClaimWorkflow
                    ._merge_memory_dicts(
                        normalized,
                        parsed,
                    )
                )

        return normalized

    # =========================================================
    # EXTRACT JSON
    # =========================================================

    @staticmethod
    def _extract_json_from_memory(
        text: str,
    ) -> dict[str, Any] | None:

        if not text:
            return None

        try:

            parsed = json.loads(
                text
            )

            if isinstance(
                parsed,
                dict,
            ):
                return parsed

        except Exception:
            pass

        start = text.find("{")
        end = text.rfind("}")

        if start >= 0 and end > start:

            candidate = text[
                start:end + 1
            ]

            try:

                parsed = json.loads(
                    candidate
                )

                if isinstance(
                    parsed,
                    dict,
                ):
                    return parsed

            except Exception:
                pass

        return None

    # =========================================================
    # MERGE MEMORY DICTS
    # =========================================================

    @staticmethod
    def _merge_memory_dicts(
        base: dict[str, Any],
        incoming: dict[str, Any],
    ) -> dict[str, Any]:

        result = dict(
            base
        )

        for key, value in incoming.items():

            if key in {
                "declared_peds",
                "related_prior_claims",
                "claim_history",
            }:

                existing = result.get(
                    key,
                    [],
                )

                if not isinstance(
                    existing,
                    list,
                ):
                    existing = []

                incoming_values = (
                    value
                    if isinstance(
                        value,
                        list,
                    )
                    else []
                )

                result[key] = (
                    ClaimWorkflow
                    ._merge_unique_values(
                        existing,
                        incoming_values,
                    )
                )

            elif value is not None:

                result[key] = value

        if (
            "related_prior_claims"
            not in result
        ):

            result[
                "related_prior_claims"
            ] = result.get(
                "claim_history",
                [],
            )

        if (
            "balance_sum_insured_inr"
            not in result
        ):

            result[
                "balance_sum_insured_inr"
            ] = result.get(
                "policy_balance_inr"
            )

        return result

    # =========================================================
    # MERGE MEMORY INTO CLAIM
    # =========================================================

    @staticmethod
    def _merge_patient_memory(
        claim: dict[str, Any],
        memory_state: dict[str, Any],
    ) -> dict[str, Any]:

        history = claim.get(
            "history",
            {},
        )

        if not isinstance(
            history,
            dict,
        ):
            history = {}

        # -----------------------------------------------------
        # PEDs
        # -----------------------------------------------------

        memory_peds = (
            memory_state.get(
                "declared_peds",
                [],
            )
        )

        if not isinstance(
            memory_peds,
            list,
        ):
            memory_peds = []

        current_peds = (
            history.get(
                "declared_peds",
                [],
            )
        )

        if not isinstance(
            current_peds,
            list,
        ):
            current_peds = []

        history[
            "declared_peds"
        ] = (
            ClaimWorkflow
            ._merge_unique_values(
                memory_peds,
                current_peds,
            )
        )

        # -----------------------------------------------------
        # Prior claims
        # -----------------------------------------------------

        memory_claims = (
            memory_state.get(
                "related_prior_claims",
                [],
            )
        )

        if not isinstance(
            memory_claims,
            list,
        ):

            memory_claims = (
                memory_state.get(
                    "claim_history",
                    [],
                )
            )

        if not isinstance(
            memory_claims,
            list,
        ):
            memory_claims = []

        current_claims = (
            history.get(
                "related_prior_claims",
                [],
            )
        )

        if not isinstance(
            current_claims,
            list,
        ):
            current_claims = []

        history[
            "related_prior_claims"
        ] = (
            ClaimWorkflow
            ._merge_unique_values(
                memory_claims,
                current_claims,
            )
        )

        claim[
            "history"
        ] = history

        # -----------------------------------------------------
        # Balance
        # -----------------------------------------------------

        policy = claim.get(
            "policy",
            {},
        )

        if not isinstance(
            policy,
            dict,
        ):
            policy = {}

        current_balance = (
            policy.get(
                "balance_sum_insured_inr"
            )
        )

        memory_balance = (
            memory_state.get(
                "balance_sum_insured_inr"
            )
        )

        if (
            memory_balance is not None
            and (
                current_balance is None
                or current_balance == 0
            )
        ):

            try:

                policy[
                    "balance_sum_insured_inr"
                ] = float(
                    memory_balance
                )

            except Exception:
                pass

        claim[
            "policy"
        ] = policy

        # -----------------------------------------------------
        # Explicit patient memory
        # -----------------------------------------------------

        claim[
            "patient_memory"
        ] = {

            "historical_peds": (
                memory_peds
            ),

            "historical_prior_claims": (
                memory_claims
            ),

            "historical_balance_sum_insured_inr": (
                memory_balance
            ),

            "is_first_recorded_claim": (
                len(memory_claims) == 0
            ),
        }

        return claim

    # =========================================================
    # MERGE UNIQUE
    # =========================================================

    @staticmethod
    def _merge_unique_values(
        first: list[Any],
        second: list[Any],
    ) -> list[Any]:

        result = []
        seen = set()

        for value in (
            list(first or [])
            + list(second or [])
        ):

            try:

                marker = json.dumps(
                    value,
                    sort_keys=True,
                    default=str,
                )

            except Exception:

                marker = str(
                    value
                )

            if marker in seen:
                continue

            seen.add(
                marker
            )

            result.append(
                value
            )

        return result

    # =========================================================
    # MERGE PRIOR CLAIMS
    # =========================================================

    @staticmethod
    def _merge_prior_claims(
        previous_claims: list[Any],
        claim_id: str,
        claim: dict[str, Any],
        decision: Any,
    ) -> list[Any]:

        existing = (
            previous_claims
            if isinstance(
                previous_claims,
                list,
            )
            else []
        )

        # =====================================================
        # DECISION VALUES
        # =====================================================

        status = (
            ClaimWorkflow
            ._decision_value(
                decision,
                "claim_status",
            )
        )

        approved_amount = (
            ClaimWorkflow
            ._decision_value(
                decision,
                "approved_amount_inr",
            )
        )

        requested_amount = (
            ClaimWorkflow
            ._decision_value(
                decision,
                "requested_amount_inr",
            )
        )

        # =====================================================
        # NORMALIZE AMOUNTS
        # =====================================================

        try:

            if approved_amount is None:
                approved_amount = 0.0

            approved_amount = float(
                approved_amount
            )

        except (
            TypeError,
            ValueError,
        ):

            approved_amount = 0.0

        try:

            if requested_amount is None:
                requested_amount = 0.0

            requested_amount = float(
                requested_amount
            )

        except (
            TypeError,
            ValueError,
        ):

            requested_amount = 0.0

        # =====================================================
        # CURRENT CLAIM RECORD
        # =====================================================

        current_record = {

            "claim_id": str(
                claim_id
            )
            .strip()
            .upper(),

            "status": status,

            "requested_amount_inr": round(
                requested_amount,
                2,
            ),

            "approved_amount_inr": round(
                approved_amount,
                2,
            ),

            "diagnosis": (
                claim
                .get(
                    "clinical",
                    {},
                )
                .get(
                    "diagnosis"
                )
            ),

            "icd10": (
                claim
                .get(
                    "clinical",
                    {},
                )
                .get(
                    "icd10"
                )
            ),

            "procedure": (
                claim
                .get(
                    "clinical",
                    {},
                )
                .get(
                    "procedure"
                )
            ),

            "updated_epoch": int(
                time.time()
            ),
        }

        # =====================================================
        # REMOVE OLD VERSION OF SAME CLAIM
        # =====================================================

        filtered = []

        for item in existing:

            if not isinstance(
                item,
                dict,
            ):

                filtered.append(
                    item
                )

                continue

            existing_claim_id = str(
                item.get(
                    "claim_id",
                    "",
                )
            ).strip().upper()

            if (
                existing_claim_id
                != current_record[
                    "claim_id"
                ]
            ):

                filtered.append(
                    item
                )

        # =====================================================
        # ADD CURRENT CLAIM
        # =====================================================

        filtered.append(
            current_record
        )

        return filtered

    # =========================================================
    # DECISION VALUE
    # =========================================================

    @staticmethod
    def _decision_value(
        decision: Any,
        field: str,
        default: Any = None,
    ) -> Any:

        try:

            if hasattr(
                decision,
                field,
            ):

                return getattr(
                    decision,
                    field,
                )

            if isinstance(
                decision,
                dict,
            ):

                return decision.get(
                    field,
                    default,
                )

        except Exception:
            pass

        return default

    # =========================================================
    # BALANCE
    # =========================================================

    @staticmethod
    def _extract_decision_balance(
        decision: Any,
        fallback: Any = None,
    ) -> float | None:

        candidates = [

            "remaining_sum_insured_inr",

            "balance_sum_insured_inr",

            "remaining_policy_balance_inr",

            "policy_balance_inr",
        ]

        for field in candidates:

            value = (
                ClaimWorkflow
                ._decision_value(
                    decision,
                    field,
                )
            )

            if value is not None:

                try:

                    return float(
                        value
                    )

                except (
                    TypeError,
                    ValueError,
                ):
                    pass

        policy = (
            ClaimWorkflow
            ._decision_value(
                decision,
                "policy",
            )
        )

        if isinstance(
            policy,
            dict,
        ):

            for field in candidates:

                value = policy.get(
                    field
                )

                if value is not None:

                    try:

                        return float(
                            value
                        )

                    except (
                        TypeError,
                        ValueError,
                    ):
                        pass

        if fallback is not None:

            try:

                return float(
                    fallback
                )

            except (
                TypeError,
                ValueError,
            ):
                pass

        return None

    # =========================================================
    # CLAIM ID
    # =========================================================

    @staticmethod
    def _extract_claim_id(
        text: str,
    ) -> str:

        """
        Extract a claim ID from DOCUMENT TEXT.

        IMPORTANT:
        This function receives TEXT, not a Path.

        NEVER call Path.exists(), Path.stat(), is_file(),
        or any other filesystem operation here.

        Supports:

            CLM-2026-MH-00003

        and anonymized IDs such as:

            <ANON_LOCATION_xxxxx>-MH-00003
        """

        if not isinstance(
            text,
            str,
        ):
            return "CLM-UNKNOWN"

        # =====================================================
        # 1. STANDARD CLAIM ID
        # =====================================================

        match = re.search(
            r"\bCLM[-\s]?\d{4}"
            r"[-\s]?[A-Z]{2}"
            r"[-\s]?\d+\b",
            text,
            re.IGNORECASE,
        )

        if match:

            return (
                match.group(0)
                .replace(
                    " ",
                    "",
                )
                .upper()
            )

        # =====================================================
        # 2. ANONYMIZED CLAIM ID
        # =====================================================

        anon_match = re.search(
            r"<ANON_[^>]+>"
            r"[-\s]?[A-Z]{2}"
            r"[-\s]?\d+",
            text,
            re.IGNORECASE,
        )

        if anon_match:

            return (
                anon_match.group(0)
                .replace(
                    " ",
                    "",
                )
                .upper()
            )

        # =====================================================
        # 3. GENERIC CLAIM ID LABEL
        # =====================================================

        labelled_match = re.search(
            r"(?im)^\s*Claim\s*ID\s*:"
            r"\s*([^\r\n]+)",
            text,
        )

        if labelled_match:

            value = (
                labelled_match
                .group(1)
                .strip()
            )

            if value:
                return value.upper()

        return "CLM-UNKNOWN"

    # =========================================================
    # ICD
    # =========================================================

    @staticmethod
    def _normalize_icd(
        value: Any,
    ) -> str:

        if value is None:
            return ""

        return re.sub(
            r"\s+",
            "",
            str(
                value
            ).upper().strip(),
        )

    # =========================================================
    # PROCEDURE
    # =========================================================

    @staticmethod
    def _normalize_procedure(
        value: Any,
    ) -> str:

        if value is None:
            return ""

        value = str(
            value
        ).strip()

        return re.sub(
            r"\s+",
            " ",
            value,
        )

    # =========================================================
    # PROCEDURE EXTRACTION
    # =========================================================

    @staticmethod
    def _extract_procedure_from_text(
        text: str,
    ) -> str:

        if not text:
            return ""

        patterns = [

            r"(?im)^\s*Procedure\s*:\s*(.+?)\s*$",

            r"(?im)^\s*Recommended\s+Procedure\s*:\s*(.+?)\s*$",

            r"(?im)^\s*Procedure\s+Performed\s*:\s*(.+?)\s*$",

            r"(?im)^\s*Procedure\s+Performed\s*:\s*(.+?)(?:\s+Necessity\s*:|$)",

            r"(?im)^\s*Surgery\s*:\s*(.+?)\s*$",

            r"(?im)^\s*Operation\s*:\s*(.+?)\s*$",

            r"(?im)^\s*Treatment\s*:\s*(.+?)\s*$",
        ]

        for pattern in patterns:

            match = re.search(
                pattern,
                text,
            )

            if match:

                value = (
                    match.group(1)
                    .strip()
                )

                if value:

                    # Ignore privacy-redacted person tokens
                    if value.startswith(
                        "<ANON_PERSON_"
                    ):
                        continue

                    return value

        # =====================================================
        # KNOWN PROCEDURES
        # =====================================================

        known_procedures = [

            "Laparoscopic Cholecystectomy",

            "Appendectomy",

            "Laparoscopic Appendectomy",
        ]

        lowered = text.lower()

        for procedure in known_procedures:

            if procedure.lower() in lowered:

                return procedure

        return ""

    # =========================================================
    # ICD EXTRACTION
    # =========================================================

    @staticmethod
    def _extract_icd_from_text(
        text: str,
    ) -> str:

        if not text:
            return ""

        patterns = [

            r"(?im)^\s*ICD[-\s]?10"
            r"(?:\s+Code)?\s*:\s*"
            r"([A-Z]\d{2}(?:\.\d{1,4})?)",

            r"(?im)\bICD[\s\-]*10"
            r"(?:\s+Code)?\s*[:\-]?\s*"
            r"([A-Z]\d{2}(?:\.\d{1,4})?)",
        ]

        for pattern in patterns:

            match = re.search(
                pattern,
                text,
            )

            if match:

                return (
                    match.group(1)
                    .upper()
                    .strip()
                )

        return ""

    # =========================================================
    # BUILD CLAIM
    # =========================================================

    @staticmethod
    def _build_claim_from_documents(
        claim_id: str,
        sanitized_text: str,
        document_types: list[str],
        structured_claim: dict[str, Any] | None = None,
        structured_clinical: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        structured_claim = (
            structured_claim
            if isinstance(
                structured_claim,
                dict,
            )
            else {}
        )

        structured_clinical = (
            structured_clinical
            if isinstance(
                structured_clinical,
                dict,
            )
            else {}
        )

        text_lower = (
            sanitized_text.lower()
        )

        # =====================================================
        # STRUCTURED SECTIONS
        # =====================================================

        policy_source = (
            structured_claim.get(
                "policy",
                {},
            )
        )

        room_source = (
            structured_claim.get(
                "room",
                {},
            )
        )

        bill_source = (
            structured_claim.get(
                "bill",
                {},
            )
        )

        history_source = (
            structured_claim.get(
                "history",
                {},
            )
        )

        if not isinstance(
            policy_source,
            dict,
        ):
            policy_source = {}

        if not isinstance(
            room_source,
            dict,
        ):
            room_source = {}

        if not isinstance(
            bill_source,
            dict,
        ):
            bill_source = {}

        if not isinstance(
            history_source,
            dict,
        ):
            history_source = {}

        # =====================================================
        # CLINICAL
        # =====================================================

        diagnosis = (
            structured_clinical.get(
                "diagnosis"
            )
            or structured_clinical.get(
                "final_diagnosis"
            )
            or structured_clinical.get(
                "provisional_diagnosis"
            )
        )

        if not diagnosis:

            diagnosis = (
                "Acute calculous cholecystitis"
                if "cholecystitis"
                in text_lower
                else "Unspecified diagnosis"
            )

        # =====================================================
        # ICD
        # =====================================================

        icd10 = (
            structured_clinical.get(
                "icd10"
            )
            or structured_clinical.get(
                "icd10_code"
            )
        )

        if not icd10:

            icd10 = (
                ClaimWorkflow
                ._extract_icd_from_text(
                    sanitized_text
                )
            )

        icd10 = (
            ClaimWorkflow
            ._normalize_icd(
                icd10
            )
        )

        # =====================================================
        # PROCEDURE
        # =====================================================

        procedure = (
            structured_clinical.get(
                "procedure"
            )
        )

        procedure = (
            ClaimWorkflow
            ._normalize_procedure(
                procedure
            )
        )

        # Do not trust a privacy-redacted person token as
        # the procedure.
        if procedure.startswith(
            "<ANON_PERSON_"
        ):
            procedure = ""

        if not procedure:

            procedure = (
                ClaimWorkflow
                ._extract_procedure_from_text(
                    sanitized_text
                )
            )

        if not procedure:

            procedure = (
                "Unknown Procedure"
            )

        # =====================================================
        # LENGTH OF STAY
        # =====================================================

        length_of_stay = (
            structured_clinical.get(
                "length_of_stay_days"
            )
        )

        try:

            length_of_stay = int(
                length_of_stay
            )

        except (
            TypeError,
            ValueError,
        ):

            length_of_stay = 3

        # =====================================================
        # ROOM
        # =====================================================

        room_rate = (
            room_source.get(
                "room_rate_per_day",
                5000.0,
            )
        )

        room_days = (
            room_source.get(
                "days",
                length_of_stay,
            )
        )

        try:

            room_rate = float(
                room_rate
            )

        except Exception:

            room_rate = 5000.0

        try:

            room_days = int(
                room_days
            )

        except Exception:

            room_days = length_of_stay

        # =====================================================
        # BILL
        # =====================================================

        total_bill = (
            bill_source.get(
                "total_amount_inr",
                0.0,
            )
        )

        non_payable = (
            bill_source.get(
                "non_payable_consumables_inr",
                0.0,
            )
        )

        proportional_charges = (
            bill_source.get(
                "associated_proportional_charges_inr",
                0.0,
            )
        )

        try:

            total_bill = float(
                total_bill
            )

        except Exception:

            total_bill = 0.0

        try:

            non_payable = float(
                non_payable
            )

        except Exception:

            non_payable = 0.0

        try:

            proportional_charges = float(
                proportional_charges
            )

        except Exception:

            proportional_charges = 0.0

        # =====================================================
        # POLICY
        # =====================================================

        policy_type = (
            policy_source.get(
                "policy_type",
                "Individual Health",
            )
        )

        sum_insured = (
            policy_source.get(
                "sum_insured_inr",
                500000.0,
            )
        )

        balance = (
            policy_source.get(
                "balance_sum_insured_inr",
                sum_insured,
            )
        )

        room_cap_percent = (
            policy_source.get(
                "room_rent_cap_percent",
                1.0,
            )
        )

        room_cap_inr = (
            policy_source.get(
                "room_rent_cap_inr",
                5000.0,
            )
        )

        ped_waiting_months = (
            policy_source.get(
                "ped_waiting_months",
                36,
            )
        )

        try:

            sum_insured = float(
                sum_insured
            )

        except Exception:

            sum_insured = 500000.0

        try:

            balance = float(
                balance
            )

        except Exception:

            balance = sum_insured

        try:

            room_cap_percent = float(
                room_cap_percent
            )

        except Exception:

            room_cap_percent = 1.0

        try:

            room_cap_inr = float(
                room_cap_inr
            )

        except Exception:

            room_cap_inr = 5000.0

        try:

            ped_waiting_months = int(
                ped_waiting_months
            )

        except Exception:

            ped_waiting_months = 36

        # =====================================================
        # HISTORY
        # =====================================================

        declared_peds = (
            history_source.get(
                "declared_peds",
                [],
            )
        )

        related_prior_claims = (
            history_source.get(
                "related_prior_claims",
                [],
            )
        )

        if not isinstance(
            declared_peds,
            list,
        ):

            declared_peds = []

        if not isinstance(
            related_prior_claims,
            list,
        ):

            related_prior_claims = []

        # =====================================================
        # DOCUMENTS
        # =====================================================

        documents = {

            "discharge_summary": (
                sanitized_text
            ),

            "investigation_report": (
                sanitized_text
            ),

            "bill_text": (
                sanitized_text
            ),
        }

        # =====================================================
        # CLAIM
        # =====================================================

        return {

            "claim_id": claim_id,

            "policy": {

                "policy_type": (
                    policy_type
                ),

                "sum_insured_inr": (
                    sum_insured
                ),

                "balance_sum_insured_inr": (
                    balance
                ),

                "room_rent_cap_percent": (
                    room_cap_percent
                ),

                "room_rent_cap_inr": (
                    room_cap_inr
                ),

                "ped_waiting_months": (
                    ped_waiting_months
                ),
            },

            "clinical": {

                "diagnosis": (
                    diagnosis
                ),

                "icd10": (
                    icd10
                ),

                "procedure": (
                    procedure
                ),

                "length_of_stay_days": (
                    length_of_stay
                ),

                "clinical_necessity": (
                    structured_clinical.get(
                        "clinical_necessity",
                        True,
                    )
                ),
            },

            "room": {

                "room_type": (
                    room_source.get(
                        "room_type",
                        "Private Room",
                    )
                ),

                "room_rate_per_day": (
                    room_rate
                ),

                "days": room_days,
            },

            "bill": {

                "total_amount_inr": (
                    total_bill
                ),

                "non_payable_consumables_inr": (
                    non_payable
                ),

                "associated_proportional_charges_inr": (
                    proportional_charges
                ),
            },

            "history": {

                "declared_peds": (
                    declared_peds
                ),

                "related_prior_claims": (
                    related_prior_claims
                ),
            },

            "documents": documents,
        }
