from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


class Settings:

    app_name = os.getenv(
        "APP_NAME",
        "Autonomous Cashless Mediclaim "
        "Pre-Auth & TPA Fraud Detection Agent",
    )

    environment = os.getenv(
        "ENVIRONMENT",
        "development",
    )

    base_dir = Path(__file__).resolve().parent

    data_dir = base_dir / "data"

    policy_dir = (
        data_dir / "policies"
    )

    claim_dir = (
        data_dir / "claims"
    )

    synthetic_claim_dir = (
        data_dir / "synthetic_claims"
    )

    storage_dir = (
        base_dir / "storage"
    )

    token_map_dir = (
        storage_dir / "token_maps"
    )

    chroma_persist_directory = os.getenv(
        "CHROMA_PERSIST_DIRECTORY",
        str(storage_dir / "chroma"),
    )

    chroma_collection = os.getenv(
        "CHROMA_COLLECTION",
        "mediclaim_policy_clauses",
    )

    ocr_enabled = (
        os.getenv(
            "OCR_ENABLED",
            "true",
        ).lower()
        == "true"
    )

    ocr_language = os.getenv(
        "OCR_LANGUAGE",
        "eng",
    )

    ocr_min_text_per_page = int(
        os.getenv(
            "OCR_MIN_TEXT_PER_PAGE",
            "30",
        )
    )

    max_document_size_mb = int(
        os.getenv(
            "MAX_DOCUMENT_SIZE_MB",
            "25",
        )
    )

    mem0_enabled = (
        os.getenv(
            "MEM0_ENABLED",
            "true",
        ).lower()
        == "true"
    )

    mem0_api_key = os.getenv(
        "MEM0_API_KEY"
    )

    langsmith_enabled = (
        os.getenv(
            "LANGCHAIN_TRACING_V2",
            "false",
        ).lower()
        == "true"
    )

    langsmith_project = os.getenv(
        "LANGCHAIN_PROJECT",
        "autonomous-mediclaim-agent",
    )

    openai_api_key = os.getenv(
        "OPENAI_API_KEY"
    )

    openai_model = os.getenv(
        "OPENAI_MODEL",
        "gpt-4o-mini",
    )


settings = Settings()

settings.storage_dir.mkdir(
    parents=True,
    exist_ok=True,
)

settings.token_map_dir.mkdir(
    parents=True,
    exist_ok=True,
)