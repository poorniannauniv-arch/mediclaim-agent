from __future__ import annotations

from config import settings

from rag.vectorstore import (
    build_policy_index,
)


def main():

    print()
    print("=" * 80)
    print(
        "BUILDING MEDICAL POLICY VECTOR INDEX"
    )
    print("=" * 80)

    print(
        f"\nPolicy directory:\n"
        f"{settings.policy_dir}"
    )

    vectorstore = (
        build_policy_index()
    )

    print(
        "\nPolicy PDFs successfully "
        "indexed."
    )

    print(
        f"Collection: "
        f"{settings.chroma_collection}"
    )

    print(
        f"Persistence: "
        f"{settings.chroma_persist_directory}"
    )


if __name__ == "__main__":
    main()