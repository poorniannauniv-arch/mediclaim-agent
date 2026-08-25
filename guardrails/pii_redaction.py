from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Dict, List

from presidio_analyzer import (
    AnalyzerEngine,
    Pattern,
    PatternRecognizer,
)
from presidio_anonymizer import AnonymizerEngine


@dataclass
class RedactionResult:
    sanitized_text: str
    token_map: Dict[str, str] = field(default_factory=dict)
    entities: List[str] = field(default_factory=list)


class IndianPIIRedactor:

    def __init__(self):
        self.analyzer = AnalyzerEngine()
        self.anonymizer = AnonymizerEngine()

        self._register_custom_recognizers()

    def _register_custom_recognizers(self):

        aadhaar_pattern = Pattern(
            name="aadhaar_pattern",
            regex=r"\b\d{4}[- ]?\d{4}[- ]?\d{4}\b",
            score=0.98,
        )

        masked_aadhaar_pattern = Pattern(
            name="masked_aadhaar_pattern",
            regex=r"\bX{4}[- ]X{4}[- ]\d{4}\b",
            score=0.99,
        )

        pan_pattern = Pattern(
            name="pan_pattern",
            regex=r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
            score=0.99,
        )

        abha_pattern = Pattern(
            name="abha_pattern",
            regex=r"\b\d{2}-\d{4}-\d{4}-\d{4}\b",
            score=0.96,
        )

        indian_phone_pattern = Pattern(
            name="indian_phone_pattern",
            regex=r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)",
            score=0.95,
        )

        ipd_pattern = Pattern(
            name="ipd_pattern",
            regex=r"\b(?:IPD|IPD[- ]?NO|IPD[- ]?NUMBER)[\s:#-]*[A-Z0-9/-]+\b",
            score=0.90,
        )

        registration_pattern = Pattern(
            name="registration_pattern",
            regex=r"\b(?:REG|REGISTRATION|UHID|MRN)[\s:#-]*[A-Z0-9/-]+\b",
            score=0.90,
        )

        recognizers = [
            PatternRecognizer(
                supported_entity="IN_AADHAAR",
                patterns=[
                    aadhaar_pattern,
                    masked_aadhaar_pattern,
                ],
            ),
            PatternRecognizer(
                supported_entity="IN_PAN",
                patterns=[pan_pattern],
            ),
            PatternRecognizer(
                supported_entity="IN_ABHA",
                patterns=[abha_pattern],
            ),
            PatternRecognizer(
                supported_entity="IN_PHONE",
                patterns=[indian_phone_pattern],
            ),
            PatternRecognizer(
                supported_entity="IN_IPD",
                patterns=[ipd_pattern],
            ),
            PatternRecognizer(
                supported_entity="IN_REGISTRATION",
                patterns=[registration_pattern],
            ),
        ]

        for recognizer in recognizers:
            self.analyzer.registry.add_recognizer(recognizer)

    def redact(self, text: str) -> RedactionResult:

        if not text:
            return RedactionResult(
                sanitized_text="",
                token_map={},
                entities=[],
            )

        results = self.analyzer.analyze(
            text=text,
            language="en",
        )

        token_map = {}

        replacements = []

        for result in results:

            original = text[result.start:result.end]

            entity = result.entity_type

            token = (
                f"<ANON_{entity}_"
                f"{uuid.uuid4().hex[:8]}>"
            )

            token_map[token] = original

            replacements.append(
                (
                    result.start,
                    result.end,
                    token,
                    entity,
                )
            )

        sanitized = text

        for start, end, token, _ in sorted(
            replacements,
            reverse=True,
        ):
            sanitized = (
                sanitized[:start]
                + token
                + sanitized[end:]
            )

        entities = list(
            dict.fromkeys(
                item[3]
                for item in replacements
            )
        )

        return RedactionResult(
            sanitized_text=sanitized,
            token_map=token_map,
            entities=entities,
        )

    def restore_authorized_output(
        self,
        text: str,
        token_map: Dict[str, str],
    ) -> str:

        restored = text

        for token, original in token_map.items():
            restored = restored.replace(
                token,
                original,
            )

        return restored