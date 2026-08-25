from __future__ import annotations

from typing import Any

from rag.vectorstore import (
    create_vectorstore,
)


class PolicyRetriever:
    """
    Policy RAG retrieval layer.

    Responsibilities
    ----------------
    - Semantic policy retrieval
    - Metadata-aware filtering
    - Room-rent rule retrieval
    - Non-payable item retrieval
    - PED / waiting-period retrieval
    - Safe fallback when metadata filters do not match
    - Normalized retrieval result format
    - Metadata diagnostics

    IMPORTANT
    ---------
    This class does NOT perform claim adjudication.

    It only retrieves policy evidence that downstream
    adjudication logic can consume.
    """

    def __init__(self):

        self.vectorstore = create_vectorstore()

    # ========================================================
    # INTERNAL HELPERS
    # ========================================================

    @staticmethod
    def _clean_filter_value(
        value: str | None,
    ) -> str | None:
        """
        Normalize metadata filter values.

        This prevents failures caused by:

            "Individual Health"
            "individual health"
            "Individual Health "

        being treated as different metadata values.

        IMPORTANT:
        This normalization is applied to the requested filter.
        The stored Chroma metadata should still ideally use
        canonical values during ingestion.
        """

        if value is None:
            return None

        value = str(value).strip()

        if not value:
            return None

        return value

    # ========================================================

    def _normalize_metadata(
        self,
        metadata: dict[str, Any],
    ) -> dict[str, Any]:

        return {
            "source": metadata.get(
                "source"
            ),

            "chunk_id": metadata.get(
                "chunk_id"
            ),

            "policy_type": metadata.get(
                "policy_type"
            ),

            "topic": metadata.get(
                "topic"
            ),

            "clause": metadata.get(
                "clause"
            ),

            "source_status": metadata.get(
                "source_status"
            ),
        }

    # ========================================================

    def _format_results(
        self,
        documents: list[Any],
    ) -> list[dict[str, Any]]:

        results: list[dict[str, Any]] = []

        for rank, document in enumerate(
            documents,
            start=1,
        ):

            metadata = (
                getattr(
                    document,
                    "metadata",
                    {},
                )
                or {}
            )

            normalized = (
                self._normalize_metadata(
                    metadata
                )
            )

            results.append(
                {
                    "rank": rank,

                    "content": (
                        getattr(
                            document,
                            "page_content",
                            "",
                        )
                    ),

                    "source": normalized[
                        "source"
                    ],

                    "chunk_id": normalized[
                        "chunk_id"
                    ],

                    "policy_type": normalized[
                        "policy_type"
                    ],

                    "topic": normalized[
                        "topic"
                    ],

                    "clause": normalized[
                        "clause"
                    ],

                    "source_status": normalized[
                        "source_status"
                    ],
                }
            )

        return results

    # ========================================================
    # SEMANTIC SEARCH
    # ========================================================

    def _semantic_search(
        self,
        query: str,
        k: int = 5,
    ) -> list[dict[str, Any]]:

        documents = (
            self.vectorstore.similarity_search(
                query,
                k=k,
            )
        )

        return self._format_results(
            documents
        )

    # ========================================================
    # METADATA DIAGNOSTICS
    # ========================================================

    def _debug_metadata(
        self,
        limit: int = 20,
    ) -> None:
        """
        Print the actual metadata stored in Chroma.

        This is extremely useful when filtered searches
        unexpectedly return zero results.

        It allows us to verify the exact values being stored
        for:

            policy_type
            topic

        without modifying the PDFs or ingestion pipeline.
        """

        try:

            collection = getattr(
                self.vectorstore,
                "_collection",
                None,
            )

            if collection is None:

                print(
                    "\nDEBUG: Vectorstore does not "
                    "expose a Chroma collection."
                )

                return

            data = collection.get(
                limit=limit,
                include=[
                    "metadatas",
                ],
            )

            metadatas = (
                data.get(
                    "metadatas",
                    [],
                )
                or []
            )

            print(
                "\n========== CHROMA METADATA DEBUG =========="
            )

            print(
                f"Documents inspected: "
                f"{len(metadatas)}"
            )

            for index, metadata in enumerate(
                metadatas,
                start=1,
            ):

                metadata = metadata or {}

                print(
                    f"\n[{index}]"
                )

                print(
                    "policy_type = "
                    f"{metadata.get('policy_type')!r}"
                )

                print(
                    "topic       = "
                    f"{metadata.get('topic')!r}"
                )

                print(
                    "source      = "
                    f"{metadata.get('source')!r}"
                )

                print(
                    "chunk_id    = "
                    f"{metadata.get('chunk_id')!r}"
                )

            print(
                "\n============================================"
            )

        except Exception as exc:

            print(
                "\nWARNING: Could not inspect "
                "Chroma metadata."
            )

            print(
                f"Reason: {exc}"
            )

    # ========================================================
    # FILTERED SEARCH
    # ========================================================

    def _filtered_search(
        self,
        query: str,
        policy_type: str | None = None,
        topic: str | None = None,
        k: int = 5,
    ) -> list[dict[str, Any]]:

        """
        Perform Chroma-compatible metadata filtering.

        Chroma compound filters require an explicit logical
        operator.

        Policy + topic:

            {
                "$and": [
                    {
                        "policy_type":
                            "Individual Health"
                    },
                    {
                        "topic":
                            "room_rent"
                    }
                ]
            }

        The filter is applied first.

        If Chroma successfully executes the filter but returns
        zero documents, we perform a diagnostic metadata check
        and then fall back to semantic retrieval.

        This prevents the RAG layer from silently returning
        nothing when metadata values do not exactly match.
        """

        policy_type = (
            self._clean_filter_value(
                policy_type
            )
        )

        topic = (
            self._clean_filter_value(
                topic
            )
        )

        # ----------------------------------------------------
        # No metadata filter
        # ----------------------------------------------------

        if (
            policy_type is None
            and topic is None
        ):

            return self._semantic_search(
                query=query,
                k=k,
            )

        # ----------------------------------------------------
        # Policy + topic
        # ----------------------------------------------------

        if (
            policy_type is not None
            and topic is not None
        ):

            metadata_filter = {
                "$and": [
                    {
                        "policy_type":
                            policy_type
                    },
                    {
                        "topic":
                            topic
                    },
                ]
            }

        # ----------------------------------------------------
        # Policy only
        # ----------------------------------------------------

        elif policy_type is not None:

            metadata_filter = {
                "policy_type":
                    policy_type
            }

        # ----------------------------------------------------
        # Topic only
        # ----------------------------------------------------

        else:

            metadata_filter = {
                "topic":
                    topic
            }

        # ----------------------------------------------------
        # Debug requested filter
        # ----------------------------------------------------

        print(
            "\nPOLICY RETRIEVAL"
        )

        print(
            f"Query        : {query}"
        )

        print(
            f"Policy Type  : {policy_type!r}"
        )

        print(
            f"Topic        : {topic!r}"
        )

        print(
            f"Metadata     : {metadata_filter}"
        )

        # ----------------------------------------------------
        # Execute filtered retrieval
        # ----------------------------------------------------

        try:

            documents = (
                self.vectorstore.similarity_search(
                    query,
                    k=k,
                    filter=metadata_filter,
                )
            )

            results = (
                self._format_results(
                    documents
                )
            )

            # ------------------------------------------------
            # Filter executed successfully but returned zero
            # ------------------------------------------------

            if not results:

                print(
                    "\nWARNING: Chroma metadata filter "
                    "returned ZERO documents."
                )

                print(
                    "The vectorstore itself may still "
                    "contain documents."
                )

                print(
                    "Inspecting stored metadata..."
                )

                self._debug_metadata(
                    limit=20
                )

                print(
                    "\nFalling back to semantic search."
                )

                return self._semantic_search(
                    query=query,
                    k=k,
                )

            # ------------------------------------------------
            # Successful filtered retrieval
            # ------------------------------------------------

            print(
                f"\nFiltered retrieval returned "
                f"{len(results)} result(s)."
            )

            return results

        except Exception as exc:

            print(
                "\nWARNING: Metadata-filtered "
                "policy retrieval failed."
            )

            print(
                f"Reason: {exc}"
            )

            print(
                "Metadata filter:"
            )

            print(
                metadata_filter
            )

            print(
                "Falling back to semantic search."
            )

            return self._semantic_search(
                query=query,
                k=k,
            )

    # ========================================================
    # GENERIC RETRIEVAL
    # ========================================================

    def retrieve(
        self,
        query: str,
        policy_type: str | None = None,
        topic: str | None = None,
        k: int = 5,
    ) -> list[dict[str, Any]]:

        return self._filtered_search(
            query=query,
            policy_type=policy_type,
            topic=topic,
            k=k,
        )

    # ========================================================
    # ROOM RENT
    # ========================================================

    def retrieve_room_rent_rules(
        self,
        policy_type: str,
        room_rate_per_day: float | None = None,
        eligible_room_rate_per_day: float | None = None,
        k: int = 5,
    ) -> list[dict[str, Any]]:

        query_parts = [
            "room rent capping",
            "room rent eligibility",
            "room category",
            "proportional deduction",
            "associated medical expenses",
        ]

        if room_rate_per_day is not None:

            query_parts.append(
                (
                    "actual room rent "
                    f"INR {room_rate_per_day} "
                    "per day"
                )
            )

        if eligible_room_rate_per_day is not None:

            query_parts.append(
                (
                    "eligible room rent "
                    f"INR {eligible_room_rate_per_day} "
                    "per day"
                )
            )

        query = " ".join(
            query_parts
        )

        return self.retrieve(
            query=query,
            policy_type=policy_type,
            topic="room_rent",
            k=k,
        )

    # ========================================================
    # NON-PAYABLE ITEMS
    # ========================================================

    def retrieve_non_payable_rules(
        self,
        policy_type: str,
        items: list[str] | None = None,
        k: int = 5,
    ) -> list[dict[str, Any]]:

        query_parts = [
            "non payable items",
            "non medical expenses",
            "consumables",
            "PPE",
            "sanitizer",
            "surgical gloves",
        ]

        if items:

            query_parts.append(
                " ".join(items)
            )

        query = " ".join(
            query_parts
        )

        return self.retrieve(
            query=query,
            policy_type=policy_type,
            topic="non_payable",
            k=k,
        )

    # ========================================================
    # PED / WAITING PERIOD
    # ========================================================

    def retrieve_ped_rules(
        self,
        policy_type: str,
        ped: str | None = None,
        policy_age_months: int | None = None,
        waiting_period_months: int | None = None,
        k: int = 5,
    ) -> list[dict[str, Any]]:

        query_parts = [
            "pre-existing disease",
            "PED",
            "waiting period",
            "policy waiting period",
            "claim applicability",
        ]

        if ped:

            query_parts.append(
                f"condition {ped}"
            )

        if policy_age_months is not None:

            query_parts.append(
                (
                    "policy age "
                    f"{policy_age_months} months"
                )
            )

        if waiting_period_months is not None:

            query_parts.append(
                (
                    "waiting period "
                    f"{waiting_period_months} months"
                )
            )

        query = " ".join(
            query_parts
        )

        return self.retrieve(
            query=query,
            policy_type=policy_type,
            topic="ped_waiting_period",
            k=k,
        )

    # ========================================================
    # GENERAL POLICY RULES
    # ========================================================

    def retrieve_general_policy_rules(
        self,
        query: str,
        policy_type: str,
        k: int = 5,
    ) -> list[dict[str, Any]]:

        return self.retrieve(
            query=query,
            policy_type=policy_type,
            k=k,
        )

    # ========================================================
    # CLAIM POLICY EVIDENCE
    # ========================================================

    def retrieve_claim_policy_evidence(
        self,
        policy_type: str,
        diagnosis: str,
        procedure: str,
        room_rate_per_day: float | None = None,
        eligible_room_rate_per_day: float | None = None,
        non_payable_items: list[str] | None = None,
        ped: str | None = None,
        policy_age_months: int | None = None,
        waiting_period_months: int | None = None,
        k: int = 5,
    ) -> dict[str, Any]:

        room_results = (
            self.retrieve_room_rent_rules(
                policy_type=policy_type,
                room_rate_per_day=room_rate_per_day,
                eligible_room_rate_per_day=(
                    eligible_room_rate_per_day
                ),
                k=k,
            )
        )

        non_payable_results = (
            self.retrieve_non_payable_rules(
                policy_type=policy_type,
                items=non_payable_items,
                k=k,
            )
        )

        ped_results = (
            self.retrieve_ped_rules(
                policy_type=policy_type,
                ped=ped,
                policy_age_months=policy_age_months,
                waiting_period_months=(
                    waiting_period_months
                ),
                k=k,
            )
        )

        general_query = (
            f"health insurance policy rules "
            f"for diagnosis {diagnosis}, "
            f"procedure {procedure}"
        )

        general_results = (
            self.retrieve_general_policy_rules(
                query=general_query,
                policy_type=policy_type,
                k=k,
            )
        )

        return {
            "room_rent": room_results,
            "non_payable": non_payable_results,
            "ped_waiting_period": ped_results,
            "general": general_results,
        }