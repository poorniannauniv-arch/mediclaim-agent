from __future__ import annotations

from rag.retriever import PolicyRetriever


def main():

    retriever = PolicyRetriever()

    # ========================================================
    # TEST 1
    # ROOM RENT
    # ========================================================

    print("\n" + "=" * 80)
    print("TEST 1 - ROOM RENT")
    print("=" * 80)

    results = (
        retriever.retrieve_room_rent_rules(

            policy_type="Individual Health",

            room_rate_per_day=8000,

            eligible_room_rate_per_day=5000,

        )
    )

    for result in results:

        print(
            f"\nRank: {result['rank']}"
        )

        print(
            f"Topic: {result['topic']}"
        )

        print(
            f"Clause: {result['clause']}"
        )

        print(
            f"Source: {result['source']}"
        )

        print(
            f"Chunk: {result['chunk_id']}"
        )

        print(
            f"\n{result['content']}"
        )

    # ========================================================
    # TEST 2
    # NON PAYABLE
    # ========================================================

    print("\n" + "=" * 80)
    print("TEST 2 - NON PAYABLE ITEMS")
    print("=" * 80)

    results = (
        retriever.retrieve_non_payable_rules(

            policy_type="Individual Health",

            items=[
                "PPE",
                "sanitizer",
                "surgical gloves",
            ],
        )
    )

    for result in results:

        print(
            f"\nRank: {result['rank']}"
        )

        print(
            f"Topic: {result['topic']}"
        )

        print(
            f"Clause: {result['clause']}"
        )

        print(
            f"Source: {result['source']}"
        )

        print(
            f"\n{result['content']}"
        )

    # ========================================================
    # TEST 3
    # PED
    # ========================================================

    print("\n" + "=" * 80)
    print("TEST 3 - PED WAITING PERIOD")
    print("=" * 80)

    results = (
        retriever.retrieve_ped_rules(

            policy_type="Individual Health",

            ped="Hypertension",

            policy_age_months=14,

            waiting_period_months=36,
        )
    )

    for result in results:

        print(
            f"\nRank: {result['rank']}"
        )

        print(
            f"Topic: {result['topic']}"
        )

        print(
            f"Clause: {result['clause']}"
        )

        print(
            f"Source: {result['source']}"
        )

        print(
            f"\n{result['content']}"
        )


if __name__ == "__main__":
    main()