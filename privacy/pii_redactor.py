from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from presidio_analyzer import (
    AnalyzerEngine,
    RecognizerRegistry,
)

from config import settings

from privacy.recognizers import (
    AadhaarRecognizer,
    PANRecognizer,
    ABHARecognizer,
    IndianPhoneRecognizer,
    HospitalIPDRecognizer,
)


@dataclass
class RedactionResult:

    sanitized_text: str

    entity_counts: dict[str, int]

    token_map: dict[str, str] = field(
        default_factory=dict
    )


class IndianPIIRedactor:

    ENTITY_TYPES = [

        "IN_AADHAAR",

        "IN_PAN",

        "IN_ABHA_ID",

        "IN_PHONE",

        "HOSPITAL_REGISTRATION_ID",

        "PERSON",

        "LOCATION",

    ]

    def __init__(self):

        registry = (
            RecognizerRegistry()
        )

        registry.load_predefined_recognizers()

        registry.add_recognizer(
            AadhaarRecognizer()
        )

        registry.add_recognizer(
            PANRecognizer()
        )

        registry.add_recognizer(
            ABHARecognizer()
        )

        registry.add_recognizer(
            IndianPhoneRecognizer()
        )

        registry.add_recognizer(
            HospitalIPDRecognizer()
        )

        self.analyzer = (
            AnalyzerEngine(
                registry=registry
            )
        )

    @staticmethod
    def _stable_token(
        entity_type: str,
        value: str,
    ) -> str:

        digest = hashlib.sha256(
            value.encode(
                "utf-8"
            )
        ).hexdigest()[:12]

        return (
            f"<ANON_"
            f"{entity_type}_"
            f"{digest}>"
        )

    def redact(
        self,
        text: str,
    ) -> RedactionResult:

        results = (
            self.analyzer.analyze(
                text=text,
                language="en",
                entities=self.ENTITY_TYPES,
            )
        )

        results = sorted(
            results,
            key=lambda x: x.start,
            reverse=True,
        )

        token_map = {}

        counts = {}

        sanitized = text

        for result in results:

            original = sanitized[
                result.start:result.end
            ]

            entity_type = (
                result.entity_type
            )

            token = (
                self._stable_token(
                    entity_type,
                    original,
                )
            )

            token_map[
                token
            ] = original

            counts[
                entity_type
            ] = (
                counts.get(
                    entity_type,
                    0,
                )
                + 1
            )

            sanitized = (
                sanitized[
                    :result.start
                ]
                + token
                + sanitized[
                    result.end:
                ]
            )

        return RedactionResult(
            sanitized_text=sanitized,
            entity_counts=counts,
            token_map=token_map,
        )

    def save_token_map(
        self,
        claim_id: str,
        token_map: dict[str, str],
    ):

        """
        IMPORTANT:

        This file contains reversible PII.

        In production:
            - encrypt it
            - restrict filesystem permissions
            - store it in a secure vault/KMS-backed
              service
            - add TTL / retention controls
        """

        path = (
            settings.token_map_dir
            / f"{claim_id}.json"
        )

        path.write_text(
            json.dumps(
                token_map,
                indent=2,
            ),
            encoding="utf-8",
        )