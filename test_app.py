from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


# ============================================================
# IMPORTS
# ============================================================

from config import settings

from memory.patient_memory import (
    PatientMemory,
)

from rag.retriever import (
    PolicyRetriever,
)

from agent.workflow import (
    ClaimWorkflow,
)


# ============================================================
# CONSOLE HELPERS
# ============================================================


def print_header(
    title: str,
):

    print()
    print("=" * 80)
    print(title)
    print("=" * 80)


def print_section(
    title: str,
):

    print()
    print("-" * 80)
    print(title)
    print("-" * 80)


def pretty_json(
    data,
):

    print(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
        )
    )


# ============================================================
# SYNTHETIC CLAIM LOADER
# ============================================================


def load_demo_claim():

    claim_file = (
        settings.synthetic_claim_dir
        / "claim_001.json"
    )

    if not claim_file.exists():

        raise FileNotFoundError(
            f"Claim file not found: "
            f"{claim_file}"
        )

    return json.loads(
        claim_file.read_text(
            encoding="utf-8"
        )
    )


# ============================================================
# SYSTEM INITIALIZATION
# ============================================================


def initialize_system():

    print_header(
        "AUTONOMOUS CASHLESS MEDICLAIM "
        "PRE-AUTH & TPA FRAUD DETECTION AGENT"
    )

    print(
        f"Environment : "
        f"{settings.environment}"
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
        f"LangSmith   : "
        f"{'ENABLED' if settings.langsmith_enabled else 'DISABLED'}"
    )

    print(
        "\nInitializing Policy Retriever..."
    )

    policy_retriever = (
        PolicyRetriever()
    )

    print(
        "Policy Retriever initialized."
    )

    print(
        "Initializing Patient Memory..."
    )

    patient_memory = (
        PatientMemory()
    )

    print(
        "Patient Memory initialized."
    )

    workflow = ClaimWorkflow(
        policy_retriever=(
            policy_retriever
        ),
        patient_memory=(
            patient_memory
        ),
    )

    print(
        "Claim Workflow initialized."
    )

    return workflow


# ============================================================
# PRIVACY DISPLAY
# ============================================================


def print_privacy_report(
    result: dict,
):

    privacy = result[
        "privacy"
    ]

    print_section(
        "1. PRIVACY / PII-PHI SECURITY REPORT"
    )

    print(
        "PII Redacted                    :",
        privacy[
            "pii_redacted"
        ],
    )

    print(
        "Raw data sent to LLM            :",
        privacy[
            "raw_data_sent_to_llm"
        ],
    )

    print(
        "Raw data sent to vector store   :",
        privacy[
            "raw_data_sent_to_vectorstore"
        ],
    )

    print(
        "Raw data sent to memory         :",
        privacy[
            "raw_data_sent_to_memory"
        ],
    )

    print(
        "\nDetected Entity Counts:"
    )

    pretty_json(
        privacy[
            "entity_counts"
        ]
    )


# ============================================================
# DECISION DISPLAY
# ============================================================


def print_decision(
    decision: dict,
):

    print_section(
        "2. CLAIM ADJUDICATION RESULT"
    )

    print(
        "Claim ID              :",
        decision[
            "claim_id"
        ],
    )

    print(
        "Anonymous Patient     :",
        decision[
            "patient_identifier_anonymized"
        ],
    )

    print(
        "Claim Status          :",
        decision[
            "claim_status"
        ],
    )

    print(
        "Requested Amount      : ₹",
        f"{decision['requested_amount_inr']:,.2f}",
    )

    print(
        "Approved Amount       : ₹",
        f"{decision['approved_amount_inr']:,.2f}",
    )

    print(
        "Guardrails Status     :",
        decision[
            "guardrails_validation_status"
        ],
    )

    print_section(
        "3. DEDUCTIONS"
    )

    deductions = decision[
        "deductions"
    ]

    if not deductions:

        print(
            "No deductions."
        )

    else:

        for index, deduction in enumerate(
            deductions,
            start=1,
        ):

            print(
                f"\nDeduction #{index}"
            )

            print(
                "Category        :",
                deduction[
                    "category"
                ],
            )

            print(
                "Amount          : ₹",
                f"{deduction['amount_inr']:,.2f}",
            )

            print(
                "Clause          :",
                deduction[
                    "clause_reference"
                ],
            )

            print(
                "Description     :",
                deduction[
                    "description"
                ],
            )


# ============================================================
# PED DISPLAY
# ============================================================


def print_ped_result(
    decision: dict,
):

    print_section(
        "4. PED / WAITING PERIOD CHECK"
    )

    ped = decision[
        "ped_waiting_period_check"
    ]

    print(
        "PED Detected         :",
        ped[
            "ped_detected"
        ],
    )

    print(
        "Claim Related        :",
        ped[
            "is_claim_related"
        ],
    )

    print(
        "Waiting Period       :",
        ped[
            "waiting_period_status"
        ],
    )


# ============================================================
# FRAUD DISPLAY
# ============================================================


def print_fraud_result(
    decision: dict,
):

    print_section(
        "5. FRAUD / ANOMALY ASSESSMENT"
    )

    fraud = decision[
        "fraud_risk_assessment"
    ]

    print(
        "Fraud Risk Level     :",
        fraud[
            "risk_level"
        ],
    )

    flags = fraud[
        "anomaly_flags"
    ]

    if not flags:

        print(
            "Anomaly Flags        : NONE"
        )

    else:

        print(
            "Anomaly Flags:"
        )

        pretty_json(
            flags
        )


# ============================================================
# TRACE DISPLAY
# ============================================================


def print_trace(
    result: dict,
):

    print_section(
        "6. AGENT EXECUTION TRACE"
    )

    for index, step in enumerate(
        result["trace"],
        start=1,
    ):

        print(
            f"{index:02d}. {step}"
        )

    print()

    print(
        "Workflow Latency     :",
        result[
            "latency_ms"
        ],
        "ms",
    )


# ============================================================
# FULL JSON OUTPUT
# ============================================================


def print_final_json(
    result: dict,
):

    print_section(
        "7. FINAL DETERMINISTIC JSON"
    )

    pretty_json(
        result[
            "decision"
        ]
    )


# ============================================================
# MAIN
# ============================================================


def main():

    try:

        workflow = (
            initialize_system()
        )

        # ----------------------------------------------------
        # Load synthetic claim
        # ----------------------------------------------------

        claim = load_demo_claim()

        print_section(
            "CLAIM RECEIVED"
        )

        print(
            "Claim ID:",
            claim[
                "claim_id"
            ],
        )

        print(
            "Patient:",
            claim[
                "patient_name"
            ],
        )

        print(
            "Requested Amount: ₹",
            f"{claim['bill']['total_amount_inr']:,.2f}",
        )

        print(
            "\nIMPORTANT:"
        )

        print(
            "The patient identifiers above "
            "are synthetic demonstration data."
        )

        # ----------------------------------------------------
        # Execute
        # ----------------------------------------------------

        print_section(
            "EXECUTING AUTONOMOUS ADJUDICATION WORKFLOW"
        )

        result = workflow.execute(
            claim
        )

        # ----------------------------------------------------
        # Console reports
        # ----------------------------------------------------

        print_privacy_report(
            result
        )

        print_decision(
            result[
                "decision"
            ]
        )

        print_ped_result(
            result[
                "decision"
            ]
        )

        print_fraud_result(
            result[
                "decision"
            ]
        )

        print_trace(
            result
        )

        print_final_json(
            result
        )

        print_header(
            "CLAIM PROCESSING COMPLETED"
        )

    except Exception as exc:

        print_header(
            "APPLICATION ERROR"
        )

        print(
            str(exc)
        )

        print()

        print(
            "Full traceback:"
        )

        traceback.print_exc()

        sys.exit(1)


if __name__ == "__main__":
    main()