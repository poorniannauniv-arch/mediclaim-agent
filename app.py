from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()


# ============================================================
# PROJECT IMPORTS
# ============================================================

from config import settings

from agent.workflow import ClaimWorkflow

from memory.patient_memory import PatientMemory

from rag.retriever import PolicyRetriever


# ============================================================
# BASE PATHS
# ============================================================

BASE_DIR = Path(
    __file__
).resolve().parent

DATA_DIR = (
    BASE_DIR / "data"
)

GENERATED_CLAIMS_DIR = (
    DATA_DIR / "generated_claims"
)


# ============================================================
# DISPLAY HELPERS
# ============================================================

def header(
    text: str,
) -> None:

    print()
    print("=" * 90)
    print(text)
    print("=" * 90)


def section(
    text: str,
) -> None:

    print()
    print("-" * 90)
    print(text)
    print("-" * 90)


def print_json(
    data: Any,
) -> None:

    print(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
        )
    )


# ============================================================
# WORKFLOW INITIALIZATION
# ============================================================

def initialize() -> ClaimWorkflow:
    """
    Initialize the production claim adjudication application.

    Runtime architecture:

        Persistent Chroma
                |
                v
        PolicyRetriever
                |
                v
        PatientMemory
          |           |
          v           v
        Mem0      Local fallback
                |
                v
        ClaimWorkflow
                |
                v
        ClaimAdjudicator
    """

    header(
        "AUTONOMOUS CASHLESS MEDICLAIM "
        "PRE-AUTH & TPA FRAUD DETECTION AGENT"
    )

    print(
        f"Environment : "
        f"{settings.environment}"
    )

    print(
        f"Policy RAG  : "
        f"{settings.chroma_collection}"
    )

    print(
        f"Chroma DB   : "
        f"{settings.chroma_persist_directory}"
    )

    print(
        f"Mem0        : "
        f"{'ENABLED' if settings.mem0_enabled else 'DISABLED'}"
    )

    print(
        f"OCR         : "
        f"{'ENABLED' if settings.ocr_enabled else 'DISABLED'}"
    )

    print(
        f"LangSmith   : "
        f"{'ENABLED' if settings.langsmith_enabled else 'DISABLED'}"
    )

    print()

    # ========================================================
    # POLICY RETRIEVER
    # ========================================================

    print(
        "Initializing Policy Retriever..."
    )

    retriever = PolicyRetriever()

    print(
        "Policy Retriever initialized."
    )

    # ========================================================
    # PATIENT MEMORY
    # ========================================================

    print(
        "Initializing Patient Memory..."
    )

    memory = PatientMemory()

    print(
        "Patient Memory initialized."
    )

    if memory.mem0:

        print(
            "Mem0 patient-state store: READY"
        )

    else:

        print(
            "Mem0 patient-state store: "
            "UNAVAILABLE"
        )

        print(
            "Local patient-memory fallback: READY"
        )

    # ========================================================
    # CLAIM WORKFLOW
    # ========================================================

    print(
        "Initializing Claim Workflow..."
    )

    workflow = ClaimWorkflow(

        policy_retriever=retriever,

        patient_memory=memory,

    )

    print(
        "Claim Workflow initialized."
    )

    print(
        "System initialization complete."
    )

    return workflow


# ============================================================
# DOCUMENT REPORT
# ============================================================

def print_documents(
    result: dict[str, Any],
) -> None:

    section(
        "1. DOCUMENT INGESTION"
    )

    documents = result.get(
        "documents",
        {},
    )

    print(
        "Documents processed:",
        documents.get(
            "count",
            "N/A",
        ),
    )

    print(
        "\nDocument types:"
    )

    document_types = documents.get(
        "types",
        [],
    )

    if document_types:

        for document_type in (
            document_types
        ):

            print(
                f"  - {document_type}"
            )

    else:

        print(
            "  N/A"
        )


# ============================================================
# PRIVACY REPORT
# ============================================================

def print_privacy(
    result: dict[str, Any],
) -> None:

    section(
        "2. PRIVACY / PII-PHI REDACTION"
    )

    privacy = result.get(
        "privacy",
        {},
    )

    print(
        "PII redacted:",
        privacy.get(
            "pii_redacted",
            "N/A",
        ),
    )

    print(
        "Raw PII sent to LLM:",
        privacy.get(
            "raw_data_sent_to_llm",
            "N/A",
        ),
    )

    print(
        "Raw PII sent to vector store:",
        privacy.get(
            "raw_data_sent_to_vectorstore",
            "N/A",
        ),
    )

    print(
        "Raw PII sent to memory:",
        privacy.get(
            "raw_data_sent_to_memory",
            "N/A",
        ),
    )

    print(
        "Token map:",
        privacy.get(
            "token_map_storage",
            "N/A",
        ),
    )

    print(
        "\nEntity counts:"
    )

    print_json(
        privacy.get(
            "entity_counts",
            {},
        )
    )


# ============================================================
# MEMORY REPORT
# ============================================================

def print_memory(
    result: dict[str, Any],
) -> None:

    section(
        "3. PATIENT MEMORY STATE"
    )

    memory = result.get(
        "memory",
        {},
    )

    if not isinstance(
        memory,
        dict,
    ):

        print(
            "No patient memory state returned."
        )

        return

    print(
        "Memory source:",
        memory.get(
            "source",
            "N/A",
        ),
    )

    state = memory.get(
        "state",
        {},
    )

    if not isinstance(
        state,
        dict,
    ):

        state = {}

    print(
        "Latest claim:",
        state.get(
            "latest_claim_id",
            "N/A",
        ),
    )

    print(
        "Latest status:",
        state.get(
            "latest_claim_status",
            "N/A",
        ),
    )

    print(
        "Policy balance:",
        (
            f"INR "
            f"{float(state.get('policy_balance_inr') or 0):,.2f}"
        ),
    )

    print(
        "Sum insured:",
        (
            f"INR "
            f"{float(state.get('sum_insured_inr') or 0):,.2f}"
        ),
    )

    print(
        "Declared PEDs:",
        state.get(
            "declared_peds",
            [],
        ),
    )

    print(
        "Claim history count:",
        len(
            state.get(
                "claim_history",
                [],
            )
        )
        if isinstance(
            state.get(
                "claim_history",
                [],
            ),
            list,
        )
        else 0,
    )


# ============================================================
# DECISION REPORT
# ============================================================

def print_decision(
    result: dict[str, Any],
) -> None:

    decision = result.get(
        "decision",
        {},
    )

    section(
        "4. ADJUDICATION DECISION"
    )

    print(
        "Claim ID:",
        decision.get(
            "claim_id",
            "N/A",
        ),
    )

    print(
        "Anonymous Patient:",
        decision.get(
            "patient_identifier_anonymized",
            "N/A",
        ),
    )

    print(
        "Status:",
        decision.get(
            "claim_status",
            "N/A",
        ),
    )

    requested = decision.get(
        "requested_amount_inr",
        0,
    )

    approved = decision.get(
        "approved_amount_inr",
        0,
    )

    try:

        requested = float(
            requested
        )

    except (
        TypeError,
        ValueError,
    ):

        requested = 0.0

    try:

        approved = float(
            approved
        )

    except (
        TypeError,
        ValueError,
    ):

        approved = 0.0

    print(
        "Requested:",
        f"INR {requested:,.2f}",
    )

    print(
        "Approved:",
        f"INR {approved:,.2f}",
    )

    print(
        "Confidence:",
        decision.get(
            "adjudication_confidence",
            "N/A",
        ),
    )

    print(
        "Guardrails:",
        decision.get(
            "guardrails_validation_status",
            "N/A",
        ),
    )


# ============================================================
# DEDUCTIONS
# ============================================================

def print_deductions(
    result: dict[str, Any],
) -> None:

    section(
        "5. DEDUCTIONS"
    )

    deductions = result.get(
        "decision",
        {},
    ).get(
        "deductions",
        [],
    )

    if not deductions:

        print(
            "No deductions."
        )

        return

    for number, deduction in enumerate(
        deductions,
        start=1,
    ):

        print(
            f"\nDeduction #{number}"
        )

        print(
            "Category:",
            deduction.get(
                "category",
                "N/A",
            ),
        )

        amount = deduction.get(
            "amount_inr",
            0,
        )

        try:

            amount = float(
                amount
            )

        except (
            TypeError,
            ValueError,
        ):

            amount = 0.0

        print(
            "Amount:",
            f"INR {amount:,.2f}",
        )

        print(
            "Clause:",
            deduction.get(
                "clause_reference",
                "N/A",
            ),
        )

        print(
            "Description:",
            deduction.get(
                "description",
                "N/A",
            ),
        )


# ============================================================
# PED REPORT
# ============================================================

def print_ped(
    result: dict[str, Any],
) -> None:

    section(
        "6. PED / WAITING PERIOD"
    )

    ped = result.get(
        "decision",
        {},
    ).get(
        "ped_waiting_period_check",
        {},
    )

    print(
        "PED:",
        ped.get(
            "ped_detected",
            "N/A",
        ),
    )

    print(
        "Claim related:",
        ped.get(
            "is_claim_related",
            "N/A",
        ),
    )

    print(
        "Status:",
        ped.get(
            "waiting_period_status",
            "N/A",
        ),
    )


# ============================================================
# FRAUD REPORT
# ============================================================

def print_fraud(
    result: dict[str, Any],
) -> None:

    section(
        "7. FRAUD / ANOMALY"
    )

    fraud = result.get(
        "decision",
        {},
    ).get(
        "fraud_risk_assessment",
        {},
    )

    print(
        "Risk:",
        fraud.get(
            "risk_level",
            "N/A",
        ),
    )

    flags = fraud.get(
        "anomaly_flags",
        [],
    )

    if not flags:

        print(
            "Anomalies: NONE"
        )

    else:

        print(
            "Anomalies:"
        )

        print_json(
            flags
        )


# ============================================================
# POLICY CITATIONS
# ============================================================

def print_citations(
    result: dict[str, Any],
) -> None:

    section(
        "8. POLICY CITATIONS"
    )

    citations = result.get(
        "decision",
        {},
    ).get(
        "policy_citations",
        [],
    )

    if not citations:

        print(
            "No policy citations returned."
        )

        return

    for citation in citations:

        print(
            f"- {citation}"
        )


# ============================================================
# EXECUTION TRACE
# ============================================================

def print_trace(
    result: dict[str, Any],
) -> None:

    section(
        "9. EXECUTION TRACE"
    )

    trace = result.get(
        "trace",
        [],
    )

    if trace:

        for number, step in enumerate(
            trace,
            start=1,
        ):

            print(
                f"{number:02d}. {step}"
            )

    else:

        print(
            "No execution trace returned."
        )

    print()

    print(
        "Latency:",
        result.get(
            "latency_ms",
            "N/A",
        ),
        "ms",
    )


# ============================================================
# FINAL JSON
# ============================================================

def print_final_json(
    result: dict[str, Any],
) -> None:

    section(
        "10. FINAL DETERMINISTIC JSON"
    )

    print_json(
        result.get(
            "decision",
            {},
        )
    )


# ============================================================
# PROCESS ONE CLAIM
# ============================================================

def process_claim(
    workflow: ClaimWorkflow,
    claim_dir: Path,
) -> dict[str, Any]:

    section(
        "PROCESSING CLAIM"
    )

    print(
        "Claim directory:",
        claim_dir,
    )

    if not claim_dir.exists():

        raise FileNotFoundError(
            "Claim directory does not exist: "
            f"{claim_dir}"
        )

    # --------------------------------------------------------
    # Verify PDFs
    # --------------------------------------------------------

    pdf_files = sorted(
        claim_dir.glob(
            "*.pdf"
        )
    )

    if not pdf_files:

        raise ValueError(
            "No PDF files found in "
            f"{claim_dir}."
        )

    print(
        "\nPDF files available:"
    )

    for pdf in pdf_files:

        print(
            f"  - {pdf.name}"
        )

    # --------------------------------------------------------
    # Inspect claim.json
    # --------------------------------------------------------

    claim_json = (
        claim_dir
        / "claim.json"
    )

    if claim_json.exists():

        try:

            with claim_json.open(
                "r",
                encoding="utf-8",
            ) as file:

                claim_data = json.load(
                    file
                )

            print()

            print(
                "Normalized claim contract:"
            )

            print(
                "  Claim ID:",
                claim_data.get(
                    "claim_id"
                ),
            )

            patient = claim_data.get(
                "patient",
                {},
            )

            if not isinstance(
                patient,
                dict,
            ):

                patient = {}

            print(
                "  Patient ID:",
                patient.get(
                    "patient_id",
                    "N/A",
                ),
            )

            print(
                "  ICD-10:",
                claim_data.get(
                    "clinical",
                    {},
                ).get(
                    "icd10"
                ),
            )

            print(
                "  Procedure:",
                claim_data.get(
                    "clinical",
                    {},
                ).get(
                    "procedure"
                ),
            )

            print(
                "  Requested:",
                (
                    "INR "
                    f"{claim_data.get('bill', {}).get('total_amount_inr', 0):,.2f}"
                ),
            )

            print(
                "  SI Balance:",
                (
                    "INR "
                    f"{claim_data.get('policy', {}).get('balance_sum_insured_inr', 0):,.2f}"
                ),
            )

        except Exception as exc:

            print(
                "Warning: Could not inspect "
                f"claim.json: {exc}"
            )

    print()

    # ========================================================
    # EXISTING WORKFLOW CONTRACT
    #
    # DO NOT CHANGE
    # ========================================================

    result = (
        workflow.execute_from_directory(
            str(
                claim_dir
            )
        )
    )

    # ========================================================
    # REPORTS
    # ========================================================

    print_documents(
        result
    )

    print_privacy(
        result
    )

    print_memory(
        result
    )

    print_decision(
        result
    )

    print_deductions(
        result
    )

    print_ped(
        result
    )

    print_fraud(
        result
    )

    print_citations(
        result
    )

    print_trace(
        result
    )

    print_final_json(
        result
    )

    return result


# ============================================================
# ARGUMENTS
# ============================================================

def parse_args():

    parser = argparse.ArgumentParser(

        description=(
            "Autonomous Cashless Mediclaim "
            "Pre-Auth & TPA Fraud Detection Agent"
        )
    )

    parser.add_argument(

        "--claim-dir",

        type=str,

        default=None,

        help=(
            "Process an existing claim directory."
        ),
    )

    parser.add_argument(

        "--claim-id",

        type=str,

        default=None,

        help=(
            "Process one generated claim."
        ),
    )

    parser.add_argument(

        "--all",

        action="store_true",

        help=(
            "Process all generated claims."
        ),
    )

    return parser.parse_args()


# ============================================================
# MAIN
# ============================================================

def main():

    args = parse_args()

    application_start = (
        time.perf_counter()
    )

    try:

        # ====================================================
        # INITIALIZE AGENT
        # ====================================================

        workflow = initialize()

        # ====================================================
        # EXTERNAL CLAIM DIRECTORY
        # ====================================================

        if args.claim_dir:

            process_claim(

                workflow,

                Path(
                    args.claim_dir
                ),
            )

            header(
                "CLAIM PROCESSING COMPLETED"
            )

            return

        # ====================================================
        # SPECIFIC CLAIM ID
        # ====================================================

        if args.claim_id:

            claim_dir = (
                GENERATED_CLAIMS_DIR
                / args.claim_id
            )

            process_claim(

                workflow,

                claim_dir,
            )

            header(
                "CLAIM PROCESSING COMPLETED"
            )

            return

        # ====================================================
        # ALL GENERATED CLAIMS
        # ====================================================

        if args.all:

            header(
                "PROCESSING GENERATED CLAIM DATASET"
            )

            if not (
                GENERATED_CLAIMS_DIR.exists()
            ):

                raise RuntimeError(
                    "Generated claims directory "
                    "does not exist.\n"
                    "Run dataset_generator.py first."
                )

            claim_dirs = sorted(

                [

                    directory

                    for directory
                    in GENERATED_CLAIMS_DIR.iterdir()

                    if directory.is_dir()

                ]

            )

            if not claim_dirs:

                raise RuntimeError(
                    "No generated claim "
                    "directories found.\n"
                    "Run dataset_generator.py first."
                )

            successful = 0
            failed = 0

            for number, claim_dir in enumerate(
                claim_dirs,
                start=1,
            ):

                print()
                print(
                    f"[{number}/{len(claim_dirs)}] "
                    f"{claim_dir.name}"
                )

                try:

                    process_claim(

                        workflow,

                        claim_dir,
                    )

                    successful += 1

                except Exception as exc:

                    failed += 1

                    print()

                    print(
                        f"ERROR processing "
                        f"{claim_dir.name}: "
                        f"{exc}"
                    )

                    traceback.print_exc()

            header(
                "ALL CLAIMS PROCESSED"
            )

            print(
                "Successful:",
                successful,
            )

            print(
                "Failed:",
                failed,
            )

            return

        # ====================================================
        # DEFAULT BEHAVIOR
        #
        # Process first generated claim
        # ====================================================

        if not (
            GENERATED_CLAIMS_DIR.exists()
        ):

            raise RuntimeError(
                "Generated claims directory "
                "does not exist.\n\n"
                "First run:\n"
                "python dataset_generator.py "
                "--count 100"
            )

        claim_dirs = sorted(

            [

                directory

                for directory
                in GENERATED_CLAIMS_DIR.iterdir()

                if directory.is_dir()

            ]

        )

        if not claim_dirs:

            raise RuntimeError(
                "No generated claims found.\n\n"
                "First run:\n"
                "python dataset_generator.py "
                "--count 100"
            )

        first_claim = claim_dirs[0]

        header(
            "AUTOMATIC DATASET -> AGENT PIPELINE"
        )

        print(
            "Automatically selected:",
            first_claim.name,
        )

        process_claim(

            workflow,

            first_claim,
        )

        total_ms = (

            time.perf_counter()
            - application_start

        ) * 1000

        print()

        print(
            f"Total application runtime: "
            f"{total_ms:.2f} ms"
        )

        header(
            "CLAIM PROCESSING COMPLETED"
        )

    except KeyboardInterrupt:

        print(
            "\nProcessing interrupted by user."
        )

        sys.exit(130)

    except Exception as exc:

        header(
            "CLAIM PROCESSING ERROR"
        )

        print(
            str(exc)
        )

        print()

        traceback.print_exc()

        sys.exit(1)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()