from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any


class PatientMemory:

    """
    Persistent patient-level memory.

    Local JSON is the authoritative structured store.

    The implementation is intentionally tolerant of different
    historical claim formats so that older generated datasets
    do not lose financial values.

    Supported approved amount fields include:

        approved_amount_inr
        approved_amount
        approvedAmount
        approved
        decision.approved_amount_inr
        decision.approved_amount

    Supported requested amount fields include:

        requested_amount_inr
        requested_amount
        requestedAmount
        total_amount_inr
        decision.requested_amount_inr
    """

    def __init__(
        self,
        storage_path: str | None = None,
        mem0_enabled: bool = False,
    ):

        self.mem0_enabled = bool(
            mem0_enabled
        )

        self._lock = threading.Lock()

        # =====================================================
        # STORAGE LOCATION
        # =====================================================

        if storage_path:

            self.storage_path = Path(
                storage_path
            )

        else:

            default_dir = Path(
                os.getenv(
                    "STORAGE_DIR",
                    "data/storage",
                )
            )

            self.storage_path = (
                default_dir
                / "patient_memory.json"
            )

        self.storage_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        # =====================================================
        # MEM0
        # =====================================================

        self.mem0 = None

        if self.mem0_enabled:

            try:

                from mem0 import Memory

                self.mem0 = Memory()

            except Exception:

                self.mem0 = None
                self.mem0_enabled = False

        # =====================================================
        # ENSURE STORE EXISTS
        # =====================================================

        if not self.storage_path.exists():

            self._write_store({})

    # =========================================================
    # READ STORE
    # =========================================================

    def _read_store(
        self,
    ) -> dict[str, Any]:

        try:

            if not self.storage_path.exists():

                return {}

            with self.storage_path.open(
                "r",
                encoding="utf-8",
            ) as handle:

                data = json.load(
                    handle
                )

            if isinstance(
                data,
                dict,
            ):

                return data

            return {}

        except Exception:

            return {}

    # =========================================================
    # WRITE STORE
    # =========================================================

    def _write_store(
        self,
        data: dict[str, Any],
    ) -> None:

        self.storage_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temp_path = (
            self.storage_path.with_suffix(
                ".tmp"
            )
        )

        with temp_path.open(
            "w",
            encoding="utf-8",
        ) as handle:

            json.dump(
                data,
                handle,
                indent=2,
                ensure_ascii=False,
            )

        temp_path.replace(
            self.storage_path
        )

    # =========================================================
    # NUMBER NORMALIZATION
    # =========================================================

    @staticmethod
    def _number(
        value: Any,
        default: float | None = None,
    ) -> float | None:

        try:

            if value is None:
                return default

            if isinstance(
                value,
                bool,
            ):
                return default

            if isinstance(
                value,
                str,
            ):

                value = (
                    value
                    .replace(",", "")
                    .replace("₹", "")
                    .replace("INR", "")
                    .strip()
                )

                if not value:
                    return default

            return float(value)

        except (
            TypeError,
            ValueError,
        ):

            return default

    # =========================================================
    # EXTRACT FINANCIAL VALUE
    # =========================================================

    @classmethod
    def _extract_amount(
        cls,
        record: dict[str, Any],
        fields: list[str],
        default: float = 0.0,
    ) -> float:

        """
        Safely extract a financial amount.

        Handles both flat and nested decision structures.
        """

        # -----------------------------------------------------
        # 1. Direct fields
        # -----------------------------------------------------

        for field in fields:

            if field in record:

                value = cls._number(
                    record.get(field),
                    None,
                )

                if value is not None:

                    return value

        # -----------------------------------------------------
        # 2. Nested decision
        # -----------------------------------------------------

        decision = record.get(
            "decision"
        )

        if isinstance(
            decision,
            dict,
        ):

            for field in fields:

                if field in decision:

                    value = cls._number(
                        decision.get(field),
                        None,
                    )

                    if value is not None:

                        return value

        # -----------------------------------------------------
        # 3. Nested claim
        # -----------------------------------------------------

        claim = record.get(
            "claim"
        )

        if isinstance(
            claim,
            dict,
        ):

            for field in fields:

                if field in claim:

                    value = cls._number(
                        claim.get(field),
                        None,
                    )

                    if value is not None:

                        return value

        return default

    # =========================================================
    # NORMALIZE CLAIM HISTORY
    # =========================================================

    @classmethod
    def _normalize_claim_record(
        cls,
        record: Any,
    ) -> dict[str, Any] | None:

        if not isinstance(
            record,
            dict,
        ):

            return None

        # =====================================================
        # CLAIM ID
        # =====================================================

        claim_id = str(
            record.get(
                "claim_id",
                record.get(
                    "claimId",
                    "",
                ),
            )
        ).strip().upper()

        # -----------------------------------------------------
        # Nested claim fallback
        # -----------------------------------------------------

        if not claim_id:

            nested_claim = record.get(
                "claim"
            )

            if isinstance(
                nested_claim,
                dict,
            ):

                claim_id = str(
                    nested_claim.get(
                        "claim_id",
                        nested_claim.get(
                            "claimId",
                            "",
                        ),
                    )
                ).strip().upper()

        if not claim_id:

            return None

        # =====================================================
        # STATUS
        # =====================================================

        status = (
            record.get("status")
            or record.get("claim_status")
            or record.get("claimStatus")
        )

        decision = record.get(
            "decision"
        )

        if (
            not status
            and isinstance(
                decision,
                dict,
            )
        ):

            status = (
                decision.get(
                    "claim_status"
                )
                or decision.get(
                    "status"
                )
            )

        # =====================================================
        # REQUESTED AMOUNT
        # =====================================================

        requested = cls._extract_amount(
            record=record,
            fields=[
                "requested_amount_inr",
                "requested_amount",
                "requestedAmount",
                "total_amount_inr",
                "total_amount",
                "claim_amount_inr",
                "claim_amount",
            ],
            default=0.0,
        )

        # =====================================================
        # APPROVED AMOUNT
        # =====================================================

        approved = cls._extract_amount(
            record=record,
            fields=[
                "approved_amount_inr",
                "approved_amount",
                "approvedAmount",
                "approved",
                "payable_amount_inr",
                "payable_amount",
                "final_approved_amount_inr",
            ],
            default=0.0,
        )

        # =====================================================
        # UPDATED TIME
        # =====================================================

        updated_epoch = (
            record.get(
                "updated_epoch"
            )
            or record.get(
                "last_updated_epoch"
            )
        )

        # =====================================================
        # NORMALIZED RECORD
        # =====================================================

        return {

            "claim_id": claim_id,

            "status": status,

            "requested_amount_inr": round(
                requested,
                2,
            ),

            "approved_amount_inr": round(
                approved,
                2,
            ),

            "updated_epoch": updated_epoch,
        }

    # =========================================================
    # NORMALIZE STATE
    # =========================================================

    @classmethod
    def _normalize_state(
        cls,
        state: Any,
    ) -> dict[str, Any]:

        if not isinstance(
            state,
            dict,
        ):

            state = {}

        # =====================================================
        # PEDS
        # =====================================================

        peds = state.get(
            "declared_peds",
            [],
        )

        if not isinstance(
            peds,
            list,
        ):

            peds = []

        # =====================================================
        # CLAIM HISTORY
        # =====================================================

        claims = state.get(
            "related_prior_claims"
        )

        if not isinstance(
            claims,
            list,
        ):

            claims = state.get(
                "claim_history",
                [],
            )

        if not isinstance(
            claims,
            list,
        ):

            claims = []

        normalized_claims = []

        for record in claims:

            normalized = (
                cls._normalize_claim_record(
                    record
                )
            )

            if normalized:

                normalized_claims.append(
                    normalized
                )

        # =====================================================
        # BALANCE
        # =====================================================

        balance = cls._number(
            state.get(
                "balance_sum_insured_inr"
            ),
            None,
        )

        if balance is None:

            balance = cls._number(
                state.get(
                    "policy_balance_inr"
                ),
                None,
            )

        # =====================================================
        # LATEST APPROVED AMOUNT
        # =====================================================

        latest_approved = cls._number(
            state.get(
                "latest_approved_amount_inr"
            ),
            None,
        )

        if latest_approved is None:

            latest_approved = cls._number(
                state.get(
                    "latest_approved_amount"
                ),
                0.0,
            )

        # =====================================================
        # LATEST STATUS
        # =====================================================

        latest_status = (
            state.get(
                "latest_status"
            )
            or state.get(
                "latest_claim_status"
            )
        )

        # =====================================================
        # NORMALIZED STATE
        # =====================================================

        return {

            "patient_token": state.get(
                "patient_token"
            ),

            "latest_claim_id": state.get(
                "latest_claim_id"
            ),

            "latest_status": latest_status,

            "latest_claim_status": latest_status,

            "latest_approved_amount_inr": (
                latest_approved
            ),

            "balance_sum_insured_inr": (
                balance
            ),

            "declared_peds": peds,

            "related_prior_claims": (
                normalized_claims
            ),

            "claim_history": (
                normalized_claims
            ),

            "last_updated_epoch": (
                state.get(
                    "last_updated_epoch"
                )
            ),

        }

    # =========================================================
    # GET PATIENT STATE
    # =========================================================

    def get_patient_state(
        self,
        patient_token: str,
    ) -> dict[str, Any]:

        patient_token = str(
            patient_token
        ).strip()

        # =====================================================
        # LOCAL JSON
        # =====================================================

        with self._lock:

            store = self._read_store()

            state = store.get(
                patient_token
            )

        if isinstance(
            state,
            dict,
        ):

            normalized = (
                self._normalize_state(
                    state
                )
            )

            return {

                "source": "local",

                "patient_token": (
                    patient_token
                ),

                "state": normalized,

            }

        # =====================================================
        # MEM0 FALLBACK
        # =====================================================

        if (
            self.mem0_enabled
            and self.mem0 is not None
        ):

            try:

                result = self.mem0.search(
                    query=(
                        "previous claims "
                        "approved amount "
                        "claim history "
                        "sum insured"
                    ),
                    user_id=patient_token,
                )

                if isinstance(
                    result,
                    list,
                ):

                    return {

                        "source": "mem0",

                        "patient_token": (
                            patient_token
                        ),

                        "memories": result,

                    }

            except Exception:

                pass

        # =====================================================
        # EMPTY MEMORY
        # =====================================================

        return {

            "source": "empty",

            "patient_token": (
                patient_token
            ),

            "state": {

                "patient_token": (
                    patient_token
                ),

                "latest_claim_id": None,

                "latest_status": None,

                "latest_claim_status": None,

                "latest_approved_amount_inr": 0.0,

                "balance_sum_insured_inr": None,

                "declared_peds": [],

                "related_prior_claims": [],

                "claim_history": [],

                "last_updated_epoch": None,

            },

        }

    # =========================================================
    # UPDATE PATIENT STATE
    # =========================================================

    def update_patient_state(
        self,
        patient_token: str,
        state: dict[str, Any],
    ) -> None:

        patient_token = str(
            patient_token
        ).strip()

        if not patient_token:

            raise ValueError(
                "patient_token cannot be empty"
            )

        normalized_state = (
            self._normalize_state(
                state
            )
        )

        normalized_state[
            "patient_token"
        ] = patient_token

        # =====================================================
        # LOCAL STORAGE
        # =====================================================

        with self._lock:

            store = self._read_store()

            existing = store.get(
                patient_token
            )

            if isinstance(
                existing,
                dict,
            ):

                existing_state = (
                    self._normalize_state(
                        existing
                    )
                )

                # =================================================
                # MERGE CLAIM HISTORY
                # =================================================

                existing_claims = (
                    existing_state.get(
                        "related_prior_claims",
                        [],
                    )
                )

                incoming_claims = (
                    normalized_state.get(
                        "related_prior_claims",
                        [],
                    )
                )

                by_claim_id = {}

                for record in (
                    existing_claims
                    + incoming_claims
                ):

                    normalized_record = (
                        self._normalize_claim_record(
                            record
                        )
                    )

                    if not normalized_record:

                        continue

                    by_claim_id[
                        normalized_record[
                            "claim_id"
                        ]
                    ] = normalized_record

                merged_claims = list(
                    by_claim_id.values()
                )

                normalized_state[
                    "related_prior_claims"
                ] = merged_claims

                normalized_state[
                    "claim_history"
                ] = merged_claims

                # =================================================
                # MERGE PEDS
                # =================================================

                old_peds = (
                    existing_state.get(
                        "declared_peds",
                        [],
                    )
                )

                new_peds = (
                    normalized_state.get(
                        "declared_peds",
                        [],
                    )
                )

                merged_peds = []

                for value in (
                    old_peds
                    + new_peds
                ):

                    if value not in merged_peds:

                        merged_peds.append(
                            value
                        )

                normalized_state[
                    "declared_peds"
                ] = merged_peds

            # =================================================
            # WRITE
            # =================================================

            store[
                patient_token
            ] = normalized_state

            self._write_store(
                store
            )

        # =====================================================
        # OPTIONAL MEM0
        # =====================================================

        if (
            self.mem0_enabled
            and self.mem0 is not None
        ):

            try:

                memory_text = json.dumps(
                    normalized_state,
                    ensure_ascii=False,
                )

                self.mem0.add(
                    memory_text,
                    user_id=patient_token,
                )

            except Exception:

                pass