
from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
)

from config import settings

from ingestion.pdf_extractor import (
    PDFExtractor,
)


class PolicyPDFLoader:
    """
    Loads policy PDFs from:

        data/master/policies/

    Extracts text using the existing PDFExtractor,
    splits the text into RAG chunks, and attaches
    structured metadata required by Milestone 2.
    """

    def __init__(self):

        self.extractor = PDFExtractor()

        self.splitter = (
            RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=150,
            )
        )

    # ==========================================================
    # POLICY TYPE
    # ==========================================================

    def _policy_type(
        self,
        text: str,
        file_path: Path | None = None,
    ) -> str:
        """
        Determine policy type.

        The file_path argument is optional so this method
        remains compatible with both text-based and
        filename-based classification.
        """

        normalized = (
            text or ""
        ).lower()

        file_name = ""

        if file_path is not None:
            file_name = (
                file_path.name.lower()
            )

        # ------------------------------------------------------
        # Explicit filename detection
        # ------------------------------------------------------

        if (
            "senior_citizen"
            in file_name
            or "senior citizen"
            in normalized
        ):
            return "Senior Citizen"

        if (
            "critical_illness"
            in file_name
            or "critical illness"
            in normalized
        ):
            return "Critical Illness"

        if (
            "individual_health"
            in file_name
        ):
            return "Individual Health"

        # ------------------------------------------------------
        # Content-based fallback
        # ------------------------------------------------------

        if (
            "senior citizen"
            in normalized
        ):
            return "Senior Citizen"

        if (
            "critical illness"
            in normalized
        ):
            return "Critical Illness"

        return "Individual Health"

    # ==========================================================
    # TOPIC DETECTION
    # ==========================================================

    def _topic(
        self,
        text: str,
        file_path: Path,
    ) -> str:
        """
        Identify the policy rule category.

        This metadata is used by the retriever for
        metadata-filtered semantic search.
        """

        normalized = (
            text or ""
        ).lower()

        file_name = (
            file_path.name.lower()
        )

        # ------------------------------------------------------
        # Filename-based detection
        # ------------------------------------------------------

        if (
            "room_rent"
            in file_name
        ):
            return "room_rent"

        if (
            "non_payable"
            in file_name
        ):
            return "non_payable"

        if (
            "_ped"
            in file_name
            or "ped"
            in file_name
        ):
            return "ped_waiting_period"

        # ------------------------------------------------------
        # Content-based detection
        # ------------------------------------------------------

        if (
            "room rent"
            in normalized
            or "room-rent"
            in normalized
            or "room capping"
            in normalized
        ):
            return "room_rent"

        if (
            "non-payable"
            in normalized
            or "non payable"
            in normalized
            or "consumable"
            in normalized
        ):
            return "non_payable"

        if (
            "pre-existing disease"
            in normalized
            or "pre existing disease"
            in normalized
            or "waiting period"
            in normalized
        ):
            return "ped"

        return "general"

    # ==========================================================
    # CLAUSE DETECTION
    # ==========================================================

    def _clause(
        self,
        text: str,
    ) -> str:
        """
        Extract a useful clause reference from the chunk.

        This is intentionally lightweight. The actual
        semantic policy text remains in page_content.
        """

        lines = (
            text.splitlines()
        )

        for line in lines:

            normalized = (
                line.strip()
            )

            if not normalized:
                continue

            lowered = (
                normalized.lower()
            )

            if (
                "clause"
                in lowered
                or "section"
                in lowered
                or "irda"
                in lowered
            ):
                return normalized

        return "POLICY_RULE"

    # ==========================================================
    # SOURCE STATUS
    # ==========================================================

    def _source_status(
        self,
        file_path: Path,
    ) -> str:

        if file_path.exists():

            return "SOURCE_DOCUMENT"

        return "SOURCE_UNAVAILABLE"

    # ==========================================================
    # LOAD
    # ==========================================================

    def load(
        self,
    ) -> list[Document]:

        documents: list[Document] = []

        policy_dir = (
            Path(
                settings.policy_dir
            )
        )

        # ------------------------------------------------------
        # Directory validation
        # ------------------------------------------------------

        if not policy_dir.exists():

            print(
                "\nPolicy directory does not exist:"
            )

            print(
                f"  {policy_dir}"
            )

            return documents

        # ------------------------------------------------------
        # Discover PDFs
        # ------------------------------------------------------

        pdf_files = sorted(
            policy_dir.glob(
                "*.pdf"
            )
        )

        print(
            "\nPolicy PDFs discovered:"
        )

        for file_path in pdf_files:

            print(
                f"  - {file_path}"
            )

        if not pdf_files:

            print(
                "\nNo policy PDFs found."
            )

            return documents

        failed_files = []

        # ------------------------------------------------------
        # Process each PDF
        # ------------------------------------------------------

        for file_path in pdf_files:

            try:

                # ==============================================
                # Extract PDF
                # ==============================================

                extracted = (
                    self.extractor.extract(
                        file_path
                    )
                )

                full_text = (
                    extracted.full_text
                    or ""
                )

                if not full_text.strip():

                    raise RuntimeError(
                        "PDFExtractor returned "
                        "empty text."
                    )

                # ==============================================
                # Determine metadata
                # ==============================================

                policy_type = (
                    self._policy_type(
                        full_text,
                        file_path,
                    )
                )

                topic = (
                    self._topic(
                        full_text,
                        file_path,
                    )
                )

                source_status = (
                    self._source_status(
                        file_path
                    )
                )

                # ==============================================
                # Split into chunks
                # ==============================================

                chunks = (
                    self.splitter.split_text(
                        full_text
                    )
                )

                if not chunks:

                    raise RuntimeError(
                        "Text extraction succeeded "
                        "but no chunks were produced."
                    )

                # ==============================================
                # Create LangChain documents
                # ==============================================

                for index, chunk in enumerate(
                    chunks
                ):

                    clause = (
                        self._clause(
                            chunk
                        )
                    )

                    documents.append(
                        Document(
                            page_content=chunk,

                            metadata={
                                "source": (
                                    file_path.name
                                ),

                                "chunk_id": (
                                    index
                                ),

                                "policy_type": (
                                    policy_type
                                ),

                                "topic": (
                                    topic
                                ),

                                "clause": (
                                    clause
                                ),

                                "document_type": (
                                    "POLICY"
                                ),

                                "source_status": (
                                    source_status
                                ),
                            },
                        )
                    )

            except Exception as exc:

                failed_files.append(
                    file_path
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

        # ------------------------------------------------------
        # Summary
        # ------------------------------------------------------

        print(
            "\nPolicy ingestion summary:"
        )

        print(
            f"  PDF files found : "
            f"{len(pdf_files)}"
        )

        print(
            f"  Chunks created  : "
            f"{len(documents)}"
        )

        print(
            f"  Failed files   : "
            f"{len(failed_files)}"
        )

        # ------------------------------------------------------
        # Diagnostic information
        # ------------------------------------------------------

        if documents:

            print(
                "\nPolicy metadata summary:"
            )

            topics = {}

            policy_types = {}

            for document in documents:

                topic = (
                    document.metadata.get(
                        "topic",
                        "unknown",
                    )
                )

                policy_type = (
                    document.metadata.get(
                        "policy_type",
                        "unknown",
                    )
                )

                topics[topic] = (
                    topics.get(
                        topic,
                        0,
                    )
                    + 1
                )

                policy_types[
                    policy_type
                ] = (
                    policy_types.get(
                        policy_type,
                        0,
                    )
                    + 1
                )

            print(
                "  Topics:"
            )

            for topic, count in (
                sorted(
                    topics.items()
                )
            ):

                print(
                    f"    {topic}: {count}"
                )

            print(
                "  Policy types:"
            )

            for policy_type, count in (
                sorted(
                    policy_types.items()
                )
            ):

                print(
                    f"    {policy_type}: "
                    f"{count}"
                )

        return documents
