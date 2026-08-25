from __future__ import annotations

from rag.vectorstore import (
    build_policy_index,
)


def main():

    print(
        "\n"
        "========================================\n"
        " BUILDING POLICY VECTOR INDEX\n"
        "========================================\n"
    )

    vectorstore = (
        build_policy_index()
    )

    print(
        "Policy documents successfully "
        "indexed into ChromaDB."
    )

    print(
        f"Collection: "
        f"{vectorstore._collection.name}"
    )


if __name__ == "__main__":
    main()