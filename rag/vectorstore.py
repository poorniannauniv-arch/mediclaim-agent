
from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain_chroma import Chroma

from config import settings

from rag.embeddings import (
    create_embeddings,
)

from rag.policy_loader import (
    PolicyPDFLoader,
)


# ============================================================
# POLICY DIRECTORY
# ============================================================
#
# IMPORTANT:
# Keep the existing project structure:
#
# data/
#   master/
#       policies/
#           individual_health_non_payable.pdf
#           individual_health_ped.pdf
#           individual_health_room_rent.pdf
#
# We intentionally do NOT move the files.
#
# ============================================================

DEFAULT_POLICY_DIRECTORY = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "master"
    / "policies"
)


def get_policy_directory() -> Path:
    """
    Return the policy directory used by Milestone 2.

    The project stores policy PDFs under:

        data/master/policies/

    We deliberately keep this location unchanged.

    If settings.policy_dir points somewhere else, the existing
    project configuration can still be used when that directory
    actually exists.
    """

    configured_directory = getattr(
        settings,
        "policy_dir",
        None,
    )

    if configured_directory:

        configured_path = Path(
            configured_directory
        )

        # Prefer the explicitly configured directory if it exists.
        if configured_path.exists():

            return configured_path

    # Otherwise use the project's existing master policy directory.
    return DEFAULT_POLICY_DIRECTORY


# ============================================================
# CREATE VECTOR STORE
# ============================================================

def create_vectorstore() -> Chroma:
    """
    Create or connect to the persistent Chroma vector store.

    This function does not ingest documents.

    It only creates/connects to the collection.
    """

    persist_directory = Path(
        settings.chroma_persist_directory
    )

    persist_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    embeddings = create_embeddings()

    return Chroma(
        collection_name=(
            settings.chroma_collection
        ),
        embedding_function=(
            embeddings
        ),
        persist_directory=(
            str(persist_directory)
        ),
    )


# ============================================================
# DISCOVER POLICY PDFs
# ============================================================

def discover_policy_pdfs(
    policy_directory: Path,
) -> list[Path]:
    """
    Discover all PDF policy documents.

    We use recursive discovery so that future policy
    subdirectories are also supported.
    """

    if not policy_directory.exists():

        print(
            "\nPolicy directory does not exist:"
        )

        print(
            f"  {policy_directory}"
        )

        return []

    pdf_files = sorted(
        policy_directory.rglob("*.pdf")
    )

    return pdf_files


# ============================================================
# VALIDATE POLICY FILES
# ============================================================

def validate_policy_files(
    pdf_files: list[Path],
) -> None:
    """
    Perform basic filesystem validation before
    attempting PDF extraction.
    """

    print(
        "\nPolicy PDFs discovered:"
    )

    for file_path in pdf_files:

        print(
            f"  - {file_path}"
        )

    invalid_files = []

    for file_path in pdf_files:

        if not file_path.is_file():

            invalid_files.append(
                (
                    file_path,
                    "Not a regular file",
                )
            )

            continue

        if file_path.stat().st_size == 0:

            invalid_files.append(
                (
                    file_path,
                    "File is empty",
                )
            )

    if invalid_files:

        print(
            "\nWARNING: Invalid policy files detected:"
        )

        for file_path, reason in invalid_files:

            print(
                f"  - {file_path}"
            )

            print(
                f"    Reason: {reason}"
            )


# ============================================================
# BUILD POLICY INDEX
# ============================================================

def build_policy_index() -> Chroma:
    """
    Build the Milestone 2 policy RAG index.

    Pipeline:

        data/master/policies/*.pdf
                    |
                    v
            PolicyPDFLoader
                    |
                    v
              PDF extraction
                    |
                    v
              Text chunks
                    |
                    v
          Metadata enrichment
                    |
                    v
                Chroma
                    |
                    v
          Persistent vector index

    Existing project logic is preserved.
    """

    policy_directory = (
        get_policy_directory()
    )

    print(
        "\n" + "=" * 80
    )

    print(
        "MILESTONE 2 - POLICY RAG INDEX BUILD"
    )

    print(
        "=" * 80
    )

    print(
        f"\nPolicy directory:"
    )

    print(
        f"{policy_directory}"
    )

    # --------------------------------------------------------
    # DIRECTORY CHECK
    # --------------------------------------------------------

    if not policy_directory.exists():

        print(
            "\nPolicy directory does not exist:"
        )

        print(
            f"  {policy_directory}"
        )

        print(
            "\nCreate the directory and place "
            "policy PDFs inside it."
        )

        raise RuntimeError(
            "Policy directory does not exist: "
            f"{policy_directory}"
        )

    # --------------------------------------------------------
    # DISCOVER PDFs
    # --------------------------------------------------------

    pdf_files = discover_policy_pdfs(
        policy_directory
    )

    if not pdf_files:

        raise RuntimeError(
            "No policy PDFs found in:\n"
            f"{policy_directory}\n\n"
            "Expected files such as:\n"
            "  individual_health_room_rent.pdf\n"
            "  individual_health_non_payable.pdf\n"
            "  individual_health_ped.pdf"
        )

    validate_policy_files(
        pdf_files
    )

    # --------------------------------------------------------
    # LOAD DOCUMENTS
    # --------------------------------------------------------

    loader = PolicyPDFLoader()

    documents = []

    extraction_failures = []

    for file_path in pdf_files:

        try:

            extracted = loader.extractor.extract(
                file_path
            )

            full_text = getattr(
                extracted,
                "full_text",
                "",
            )

            if not full_text:

                extraction_failures.append(
                    (
                        file_path,
                        "No text extracted",
                    )
                )

                print(
                    "\nWARNING: Failed to extract:"
                )

                print(
                    f"  {file_path}"
                )

                print(
                    "  Reason: No text extracted"
                )

                continue

            # ------------------------------------------------
            # DETERMINE POLICY TYPE
            # ------------------------------------------------

            policy_type = (
                loader._policy_type(
                    full_text
                )
            )

            # ------------------------------------------------
            # CHUNK DOCUMENT
            # ------------------------------------------------

            chunks = (
                loader.splitter.split_text(
                    full_text
                )
            )

            if not chunks:

                extraction_failures.append(
                    (
                        file_path,
                        "Text extracted but no chunks generated",
                    )
                )

                print(
                    "\nWARNING: No chunks created:"
                )

                print(
                    f"  {file_path}"
                )

                continue

            # ------------------------------------------------
            # CREATE LANGCHAIN DOCUMENTS
            # ------------------------------------------------

            for index, chunk in enumerate(
                chunks
            ):

                if not chunk.strip():

                    continue

                documents.append(
                    {
                        "page_content": chunk,
                        "metadata": {
                            "source": (
                                file_path.name
                            ),
                            "chunk_id": index,
                            "policy_type": (
                                policy_type
                            ),
                            "document_type": (
                                "POLICY"
                            ),
                            "source_status": (
                                "SOURCE_DOCUMENT"
                            ),
                            "file_path": (
                                str(file_path)
                            ),
                        },
                    }
                )

        except Exception as exc:

            extraction_failures.append(
                (
                    file_path,
                    str(exc),
                )
            )

            print(
                "\nWARNING: Failed to extract:"
            )

            print(
                f"  {file_path}"
            )

            print(
                f"  Reason: {exc}"
            )

    # --------------------------------------------------------
    # INGESTION SUMMARY
    # --------------------------------------------------------

    print(
        "\nPolicy ingestion summary:"
    )

    print(
        f"  PDF files found : {len(pdf_files)}"
    )

    print(
        f"  Chunks created  : {len(documents)}"
    )

    print(
        f"  Failed files   : {len(extraction_failures)}"
    )

    # --------------------------------------------------------
    # EXTRACTION FAILURE
    # --------------------------------------------------------

    if not documents:

        print(
            "\nNo policy documents could be indexed."
        )

        print(
            "\nThe PDFs were discovered, but "
            "PDFExtractor could not produce text."
        )

        print(
            "\nCheck that the files are:"
        )

        print(
            "  1. Valid PDF files"
        )

        print(
            "  2. Readable by the current PDF extractor"
        )

        print(
            "  3. Not corrupted"
        )

        print(
            "  4. Not image-only scanned PDFs "
            "unless OCR is configured"
        )

        raise RuntimeError(
            "No policy PDFs could be extracted "
            "or indexed from:\n"
            f"{policy_directory}"
        )

    # --------------------------------------------------------
    # CREATE VECTORSTORE
    # --------------------------------------------------------

    vectorstore = create_vectorstore()

    # --------------------------------------------------------
    # CONVERT TO LANGCHAIN DOCUMENTS
    # --------------------------------------------------------

    from langchain_core.documents import (
        Document,
    )

    langchain_documents = []

    for item in documents:

        langchain_documents.append(
            Document(
                page_content=(
                    item["page_content"]
                ),
                metadata=(
                    item["metadata"]
                ),
            )
        )

    # --------------------------------------------------------
    # ADD DOCUMENTS
    # --------------------------------------------------------

    vectorstore.add_documents(
        langchain_documents
    )

    # --------------------------------------------------------
    # FINAL SUMMARY
    # --------------------------------------------------------

    print(
        "\n" + "=" * 80
    )

    print(
        "POLICY RAG INDEX BUILD COMPLETE"
    )

    print(
        "=" * 80
    )

    print(
        f"\nPolicy directory:"
        f"\n  {policy_directory}"
    )

    print(
        f"\nPDF files indexed:"
        f"\n  {len(pdf_files)}"
    )

    print(
        f"\nChunks indexed:"
        f"\n  {len(langchain_documents)}"
    )

    print(
        f"\nChroma collection:"
        f"\n  {settings.chroma_collection}"
    )

    print(
        f"\nChroma persistence:"
        f"\n  {settings.chroma_persist_directory}"
    )

    print(
        "\nMilestone 2 policy ingestion is ready "
        "for retrieval testing."
    )

    return vectorstore
