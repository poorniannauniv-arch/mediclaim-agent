from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from privacy.pii_redactor import (
    IndianPIIRedactor,
)

from ingestion.claim_parser import (
    ClaimDocumentBundle,
)


@dataclass
class SanitizedClaimBundle:

    documents: list[dict[str, Any]]

    combined_text: str

    entity_counts: dict[str, int]

    token_map: dict[str, str]


class ClaimPrivacyPipeline:

    def __init__(self):

        self.redactor = (
            IndianPIIRedactor()
        )

    def sanitize(
        self,
        bundle: ClaimDocumentBundle,
    ) -> SanitizedClaimBundle:

        sanitized_documents = []

        all_counts = {}

        all_tokens = {}

        for document in (
            bundle.documents
        ):

            result = (
                self.redactor.redact(
                    document.text
                )
            )

            sanitized_documents.append(
                {
                    "file_name": (
                        document.file_name
                    ),
                    "document_type": (
                        document.document_type
                    ),
                    "text": (
                        result.sanitized_text
                    ),
                    "extraction_method": (
                        document.extraction_method
                    ),
                }
            )

            for entity, count in (
                result.entity_counts.items()
            ):

                all_counts[
                    entity
                ] = (
                    all_counts.get(
                        entity,
                        0,
                    )
                    + count
                )

            all_tokens.update(
                result.token_map
            )

        combined = "\n\n".join(
            (
                f"DOCUMENT: "
                f"{document['file_name']}\n"
                f"TYPE: "
                f"{document['document_type']}\n\n"
                f"{document['text']}"
            )
            for document in sanitized_documents
        )

        return SanitizedClaimBundle(
            documents=(
                sanitized_documents
            ),
            combined_text=combined,
            entity_counts=all_counts,
            token_map=all_tokens,
        )