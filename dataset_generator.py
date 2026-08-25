
from __future__ import annotations

import argparse
import json
import random
import shutil
from pathlib import Path
from typing import Any

# ============================================================
# OPTIONAL PDF GENERATION
# ============================================================

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    REPORTLAB_AVAILABLE = True

except ImportError:
    REPORTLAB_AVAILABLE = False


# ============================================================
# PROJECT PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"

GENERATED_CLAIMS_DIR = (
    DATA_DIR / "generated_claims"
)

MASTER_POLICY_DIR = (
    DATA_DIR / "master" / "policies"
)


# ============================================================
# DATASET SETTINGS
# ============================================================

DEFAULT_COUNT = 100

RANDOM_SEED = 2026

random.seed(RANDOM_SEED)


# ============================================================
# STABLE SYNTHETIC PATIENT POOL
# ============================================================
#
# IMPORTANT:
#
# Multiple claims intentionally belong to the same patient.
#
# This is what allows:
#
#   Claim 1  -> PAT-00001
#   Claim 11 -> PAT-00001
#   Claim 21 -> PAT-00001
#
# to resolve to the same anonymous patient token in workflow.py.
#
# No real patient identifiers are used.
# ============================================================

PATIENT_POOL: list[dict[str, Any]] = [

    {
        "patient_id": "PAT-00001",
        "patient_name": "Synthetic Patient 001",
        "declared_peds": [],
    },

    {
        "patient_id": "PAT-00002",
        "patient_name": "Synthetic Patient 002",
        "declared_peds": [
            "Hypertension",
        ],
    },

    {
        "patient_id": "PAT-00003",
        "patient_name": "Synthetic Patient 003",
        "declared_peds": [
            "Type 2 Diabetes Mellitus",
        ],
    },

    {
        "patient_id": "PAT-00004",
        "patient_name": "Synthetic Patient 004",
        "declared_peds": [
            "Hypertension",
            "Type 2 Diabetes Mellitus",
        ],
    },

    {
        "patient_id": "PAT-00005",
        "patient_name": "Synthetic Patient 005",
        "declared_peds": [
            "Asthma",
        ],
    },

    {
        "patient_id": "PAT-00006",
        "patient_name": "Synthetic Patient 006",
        "declared_peds": [],
    },

    {
        "patient_id": "PAT-00007",
        "patient_name": "Synthetic Patient 007",
        "declared_peds": [
            "Hypertension",
        ],
    },

    {
        "patient_id": "PAT-00008",
        "patient_name": "Synthetic Patient 008",
        "declared_peds": [
            "Hypothyroidism",
        ],
    },

    {
        "patient_id": "PAT-00009",
        "patient_name": "Synthetic Patient 009",
        "declared_peds": [],
    },

    {
        "patient_id": "PAT-00010",
        "patient_name": "Synthetic Patient 010",
        "declared_peds": [
            "Hypertension",
            "Dyslipidemia",
        ],
    },
]


# ============================================================
# CLINICAL SCENARIOS
# ============================================================
#
# These remain compatible with the current adjudicator contract.
#
# ICD K80.0 MUST use:
#
#   Laparoscopic Cholecystectomy
#
# ============================================================

CLINICAL_SCENARIOS: list[dict[str, Any]] = [

    {
        "diagnosis": (
            "Acute calculous cholecystitis"
        ),
        "provisional_diagnosis": (
            "Acute cholecystitis"
        ),
        "final_diagnosis": (
            "Acute calculous cholecystitis"
        ),
        "icd10": "K80.0",
        "icd10_code": "K80.0",
        "procedure": (
            "Laparoscopic Cholecystectomy"
        ),
        "length_of_stay_days": 3,
        "clinical_necessity": True,
    },

    {
        "diagnosis": (
            "Acute appendicitis"
        ),
        "provisional_diagnosis": (
            "Acute appendicitis"
        ),
        "final_diagnosis": (
            "Acute appendicitis"
        ),
        "icd10": "K35.80",
        "icd10_code": "K35.80",
        "procedure": "Appendectomy",
        "length_of_stay_days": 3,
        "clinical_necessity": True,
    },

]


# ============================================================
# POLICY SCENARIOS
# ============================================================

POLICY_SCENARIOS: list[dict[str, Any]] = [

    {
        "policy_type": "Individual Health",
        "sum_insured_inr": 500000.0,
        "room_rent_cap_percent": 1.0,
        "room_rent_cap_inr": 5000.0,
        "ped_waiting_months": 36,
    },

    {
        "policy_type": "Individual Health",
        "sum_insured_inr": 500000.0,
        "room_rent_cap_percent": 1.0,
        "room_rent_cap_inr": 5000.0,
        "ped_waiting_months": 36,
    },

]


# ============================================================
# BILL SCENARIOS
# ============================================================

BILL_SCENARIOS: list[dict[str, Any]] = [

    {
        "total_amount_inr": 120000.0,
        "non_payable_consumables_inr": 12000.0,
        "associated_proportional_charges_inr": 29600.0,
    },

    {
        "total_amount_inr": 95000.0,
        "non_payable_consumables_inr": 8000.0,
        "associated_proportional_charges_inr": 15000.0,
    },

    {
        "total_amount_inr": 150000.0,
        "non_payable_consumables_inr": 15000.0,
        "associated_proportional_charges_inr": 35000.0,
    },

]


# ============================================================
# ROOM SCENARIOS
# ============================================================

ROOM_SCENARIOS: list[dict[str, Any]] = [

    {
        "room_type": "Private Room",
        "room_rate_per_day": 8000.0,
        "days": 3,
    },

    {
        "room_type": "Private Room",
        "room_rate_per_day": 5000.0,
        "days": 3,
    },

    {
        "room_type": "Semi Private Room",
        "room_rate_per_day": 4000.0,
        "days": 4,
    },

]


# ============================================================
# HELPERS
# ============================================================

def ensure_directories() -> None:
    """
    Create required directories.

    Policy PDFs are NOT created or moved here.
    """

    GENERATED_CLAIMS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )


def get_patient_for_claim(
    claim_number: int,
) -> dict[str, Any]:
    """
    Deterministically assign a stable patient to a claim.

    With 10 patients:

        Claim 1  -> PAT-00001
        Claim 2  -> PAT-00002
        ...
        Claim 10 -> PAT-00010
        Claim 11 -> PAT-00001

    This is intentional because the patient-memory feature
    requires multiple claims belonging to the same patient.
    """

    index = (
        (claim_number - 1)
        % len(PATIENT_POOL)
    )

    return dict(
        PATIENT_POOL[index]
    )


def get_claim_id(
    claim_number: int,
) -> str:
    """
    Generate the canonical claim ID used by the project.
    """

    return (
        f"CLM-2026-MH-{claim_number:05d}"
    )


def add_patient_identity(
    claim: dict[str, Any],
    patient: dict[str, Any],
) -> dict[str, Any]:
    """
    Add a stable synthetic patient identity.

    workflow.py will hash this identifier before it is used
    by patient memory.
    """

    patient_id = str(
        patient.get(
            "patient_id",
            "",
        )
    ).strip()

    patient_name = str(
        patient.get(
            "patient_name",
            "",
        )
    ).strip()

    claim["patient"] = {

        "patient_id": patient_id,

        "patient_name": patient_name,

    }

    # Root-level compatibility field.

    claim["patient_id"] = patient_id

    return claim


def safe_float(
    value: Any,
    default: float = 0.0,
) -> float:

    try:
        return float(value)

    except (
        TypeError,
        ValueError,
    ):
        return default


def safe_int(
    value: Any,
    default: int = 0,
) -> int:

    try:
        return int(value)

    except (
        TypeError,
        ValueError,
    ):
        return default


# ============================================================
# CLAIM BUILDER
# ============================================================

def build_claim(
    claim_number: int,
) -> dict[str, Any]:
    """
    Build one complete canonical synthetic claim.
    """

    claim_id = get_claim_id(
        claim_number
    )

    patient = get_patient_for_claim(
        claim_number
    )

    clinical = dict(
        CLINICAL_SCENARIOS[
            (claim_number - 1)
            % len(CLINICAL_SCENARIOS)
        ]
    )

    policy = dict(
        POLICY_SCENARIOS[
            (claim_number - 1)
            % len(POLICY_SCENARIOS)
        ]
    )

    bill = dict(
        BILL_SCENARIOS[
            (claim_number - 1)
            % len(BILL_SCENARIOS)
        ]
    )

    room = dict(
        ROOM_SCENARIOS[
            (claim_number - 1)
            % len(ROOM_SCENARIOS)
        ]
    )

    # --------------------------------------------------------
    # Determine previous claims for this patient.
    # --------------------------------------------------------

    patient_index = (
        (claim_number - 1)
        % len(PATIENT_POOL)
    )

    previous_claim_count = (
        (claim_number - 1)
        // len(PATIENT_POOL)
    )

    # --------------------------------------------------------
    # PED behaviour
    # --------------------------------------------------------
    #
    # First claim:
    #
    #   declared_peds = patient's declared PEDs
    #
    # Later claims:
    #
    #   same PEDs continue to be available.
    #
    # --------------------------------------------------------

    declared_peds = list(
        patient.get(
            "declared_peds",
            [],
        )
    )

    if previous_claim_count == 0:

        related_prior_claims: list[
            dict[str, Any]
        ] = []

    else:

        related_prior_claims = []

        for previous_round in range(
            previous_claim_count
        ):

            previous_claim_number = (
                patient_index
                + 1
                + (
                    previous_round
                    * len(PATIENT_POOL)
                )
            )

            previous_claim_id = (
                get_claim_id(
                    previous_claim_number
                )
            )

            related_prior_claims.append(
                {
                    "claim_id": (
                        previous_claim_id
                    ),

                    "status": (
                        "APPROVED"
                    ),

                    "approved_amount_inr": (
                        0.0
                    ),
                }
            )

    # --------------------------------------------------------
    # Policy balance
    # --------------------------------------------------------
    #
    # Start every synthetic patient's policy at 500,000.
    #
    # For later claims, we reduce the balance deterministically.
    #
    # This gives the patient-memory layer meaningful historical
    # policy information to retrieve.
    # --------------------------------------------------------

    starting_sum_insured = safe_float(
        policy.get(
            "sum_insured_inr",
            500000.0,
        ),
        500000.0,
    )

    previous_approved_total = (
        previous_claim_count
        * 50000.0
    )

    current_balance = max(
        0.0,
        starting_sum_insured
        - previous_approved_total,
    )

    policy[
        "balance_sum_insured_inr"
    ] = current_balance

    # --------------------------------------------------------
    # Build canonical claim.
    # --------------------------------------------------------

    claim: dict[str, Any] = {

        "claim_id": claim_id,

        "patient": {
            "patient_id": (
                patient["patient_id"]
            ),
            "patient_name": (
                patient["patient_name"]
            ),
        },

        "patient_id": (
            patient["patient_id"]
        ),

        "policy": {

            "policy_type": (
                policy["policy_type"]
            ),

            "sum_insured_inr": (
                starting_sum_insured
            ),

            "balance_sum_insured_inr": (
                current_balance
            ),

            "room_rent_cap_percent": (
                safe_float(
                    policy.get(
                        "room_rent_cap_percent",
                        1.0,
                    ),
                    1.0,
                )
            ),

            "room_rent_cap_inr": (
                safe_float(
                    policy.get(
                        "room_rent_cap_inr",
                        5000.0,
                    ),
                    5000.0,
                )
            ),

            "ped_waiting_months": (
                safe_int(
                    policy.get(
                        "ped_waiting_months",
                        36,
                    ),
                    36,
                )
            ),

        },

        "clinical": {

            "diagnosis": (
                clinical["diagnosis"]
            ),

            "provisional_diagnosis": (
                clinical[
                    "provisional_diagnosis"
                ]
            ),

            "final_diagnosis": (
                clinical[
                    "final_diagnosis"
                ]
            ),

            "icd10": (
                clinical["icd10"]
            ),

            "icd10_code": (
                clinical["icd10_code"]
            ),

            "procedure": (
                clinical["procedure"]
            ),

            "length_of_stay_days": (
                safe_int(
                    clinical[
                        "length_of_stay_days"
                    ],
                    3,
                )
            ),

            "clinical_necessity": (
                bool(
                    clinical.get(
                        "clinical_necessity",
                        True,
                    )
                )
            ),

        },

        "room": {

            "room_type": (
                room["room_type"]
            ),

            "room_rate_per_day": (
                safe_float(
                    room[
                        "room_rate_per_day"
                    ]
                )
            ),

            "days": (
                safe_int(
                    room["days"],
                    3,
                )
            ),

        },

        "bill": {

            "total_amount_inr": (
                safe_float(
                    bill[
                        "total_amount_inr"
                    ]
                )
            ),

            "non_payable_consumables_inr": (
                safe_float(
                    bill[
                        "non_payable_consumables_inr"
                    ]
                )
            ),

            "associated_proportional_charges_inr": (
                safe_float(
                    bill[
                        "associated_proportional_charges_inr"
                    ]
                )
            ),

        },

        "history": {

            "declared_peds": (
                declared_peds
            ),

            "related_prior_claims": (
                related_prior_claims
            ),

        },

    }

    return claim


# ============================================================
# SAVE CLAIM JSON
# ============================================================

def save_claim_json(
    claim: dict[str, Any],
) -> Path:
    """
    Save claim.json into:

        data/generated_claims/<claim_id>/
    """

    claim_id = str(
        claim.get(
            "claim_id",
            "CLM-UNKNOWN",
        )
    )

    claim_dir = (
        GENERATED_CLAIMS_DIR
        / claim_id
    )

    claim_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    claim_file = (
        claim_dir / "claim.json"
    )

    claim_file.write_text(
        json.dumps(
            claim,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return claim_file


# ============================================================
# PDF TEXT HELPER
# ============================================================

def _safe_pdf_text(
    value: Any,
) -> str:

    if value is None:
        return ""

    text = str(value)

    # reportlab's default Helvetica does not handle all
    # Unicode characters. Keep generated synthetic documents
    # simple and safe.

    return (
        text
        .replace("₹", "INR")
        .replace("–", "-")
        .replace("—", "-")
    )


# ============================================================
# PDF WRITER
# ============================================================

def _write_pdf(
    path: Path,
    title: str,
    lines: list[str],
) -> None:
    """
    Write a simple synthetic claim document.
    """

    if not REPORTLAB_AVAILABLE:

        raise RuntimeError(
            "reportlab is not installed.\n"
            "Install it with:\n"
            "pip install reportlab"
        )

    pdf = canvas.Canvas(
        str(path),
        pagesize=A4,
    )

    width, height = A4

    y = height - 50

    pdf.setFont(
        "Helvetica-Bold",
        14,
    )

    pdf.drawString(
        50,
        y,
        _safe_pdf_text(title),
    )

    y -= 30

    pdf.setFont(
        "Helvetica",
        10,
    )

    for raw_line in lines:

        line = _safe_pdf_text(
            raw_line
        )

        # Basic wrapping.

        max_chars = 100

        if not line:

            chunks = [""]

        else:

            chunks = [
                line[
                    start:start + max_chars
                ]
                for start in range(
                    0,
                    len(line),
                    max_chars,
                )
            ]

        for chunk in chunks:

            if y < 50:

                pdf.showPage()

                pdf.setFont(
                    "Helvetica",
                    10,
                )

                y = height - 50

            pdf.drawString(
                50,
                y,
                chunk,
            )

            y -= 15

    pdf.save()


# ============================================================
# CREATE CLAIM PDFS
# ============================================================

def create_claim_pdfs(
    claim: dict[str, Any],
) -> list[Path]:
    """
    Create the three PDFs expected by ClaimDocumentParser:

        discharge_summary.pdf
        investigation_report.pdf
        bill.pdf

    They are stored inside the claim directory.
    """

    claim_id = str(
        claim.get(
            "claim_id",
            "CLM-UNKNOWN",
        )
    )

    claim_dir = (
        GENERATED_CLAIMS_DIR
        / claim_id
    )

    claim_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    patient = claim.get(
        "patient",
        {},
    )

    if not isinstance(
        patient,
        dict,
    ):
        patient = {}

    clinical = claim.get(
        "clinical",
        {},
    )

    if not isinstance(
        clinical,
        dict,
    ):
        clinical = {}

    policy = claim.get(
        "policy",
        {},
    )

    if not isinstance(
        policy,
        dict,
    ):
        policy = {}

    room = claim.get(
        "room",
        {},
    )

    if not isinstance(
        room,
        dict,
    ):
        room = {}

    bill = claim.get(
        "bill",
        {},
    )

    if not isinstance(
        bill,
        dict,
    ):
        bill = {}

    history = claim.get(
        "history",
        {},
    )

    if not isinstance(
        history,
        dict,
    ):
        history = {}

    patient_id = (
        patient.get(
            "patient_id",
            "",
        )
    )

    # --------------------------------------------------------
    # DISCHARGE SUMMARY
    # --------------------------------------------------------

    discharge_pdf = (
        claim_dir
        / "discharge_summary.pdf"
    )

    discharge_lines = [

        f"Claim ID: {claim_id}",

        f"Patient ID: {patient_id}",

        (
            "Diagnosis: "
            f"{clinical.get('diagnosis', '')}"
        ),

        (
            "Provisional Diagnosis: "
            f"{clinical.get('provisional_diagnosis', '')}"
        ),

        (
            "Final Diagnosis: "
            f"{clinical.get('final_diagnosis', '')}"
        ),

        (
            "ICD-10: "
            f"{clinical.get('icd10', '')}"
        ),

        (
            "Procedure: "
            f"{clinical.get('procedure', '')}"
        ),

        (
            "Length of Stay: "
            f"{clinical.get('length_of_stay_days', 0)} days"
        ),

        (
            "Clinical Necessity: "
            f"{clinical.get('clinical_necessity', True)}"
        ),

    ]

    _write_pdf(
        discharge_pdf,
        "DISCHARGE SUMMARY",
        discharge_lines,
    )

    # --------------------------------------------------------
    # INVESTIGATION REPORT
    # --------------------------------------------------------

    investigation_pdf = (
        claim_dir
        / "investigation_report.pdf"
    )

    investigation_lines = [

        f"Claim ID: {claim_id}",

        f"Patient ID: {patient_id}",

        (
            "Diagnosis: "
            f"{clinical.get('diagnosis', '')}"
        ),

        (
            "ICD-10 Code: "
            f"{clinical.get('icd10', '')}"
        ),

        (
            "Procedure Performed: "
            f"{clinical.get('procedure', '')}"
        ),

        (
            "Clinical Necessity: "
            f"{clinical.get('clinical_necessity', True)}"
        ),

        (
            "Investigation finding: "
            "Clinical documentation supports the "
            "submitted diagnosis and treatment."
        ),

    ]

    _write_pdf(
        investigation_pdf,
        "INVESTIGATION REPORT",
        investigation_lines,
    )

    # --------------------------------------------------------
    # BILL
    # --------------------------------------------------------

    bill_pdf = (
        claim_dir
        / "bill.pdf"
    )

    bill_lines = [

        f"Claim ID: {claim_id}",

        f"Patient ID: {patient_id}",

        (
            "Total Bill Amount INR: "
            f"{bill.get('total_amount_inr', 0)}"
        ),

        (
            "Non-Payable Consumables INR: "
            f"{bill.get('non_payable_consumables_inr', 0)}"
        ),

        (
            "Associated Proportional Charges INR: "
            f"{bill.get('associated_proportional_charges_inr', 0)}"
        ),

        (
            "Room Type: "
            f"{room.get('room_type', '')}"
        ),

        (
            "Room Rate Per Day INR: "
            f"{room.get('room_rate_per_day', 0)}"
        ),

        (
            "Room Days: "
            f"{room.get('days', 0)}"
        ),

        (
            "Policy Type: "
            f"{policy.get('policy_type', '')}"
        ),

        (
            "Sum Insured INR: "
            f"{policy.get('sum_insured_inr', 0)}"
        ),

        (
            "Balance Sum Insured INR: "
            f"{policy.get('balance_sum_insured_inr', 0)}"
        ),

        (
            "Declared PEDs: "
            f"{history.get('declared_peds', [])}"
        ),

    ]

    _write_pdf(
        bill_pdf,
        "HOSPITAL BILL",
        bill_lines,
    )

    return [

        discharge_pdf,

        investigation_pdf,

        bill_pdf,

    ]


# ============================================================
# VALIDATE GENERATED CLAIM
# ============================================================

def validate_claim_directory(
    claim_dir: Path,
) -> bool:
    """
    Validate that the generated claim directory contains
    everything required by the application.
    """

    required_files = [

        "claim.json",

        "discharge_summary.pdf",

        "investigation_report.pdf",

        "bill.pdf",

    ]

    missing = [

        filename

        for filename in required_files

        if not (
            claim_dir / filename
        ).exists()

    ]

    if missing:

        print(
            "[ERROR] Missing files in "
            f"{claim_dir}: {missing}"
        )

        return False

    return True


# ============================================================
# GENERATE DATASET
# ============================================================

def generate_dataset(
    count: int = DEFAULT_COUNT,
    clean: bool = True,
) -> list[dict[str, Any]]:
    """
    Generate the complete synthetic dataset.
    """

    ensure_directories()

    if count <= 0:

        raise ValueError(
            "count must be greater than zero."
        )

    # --------------------------------------------------------
    # CLEAN OLD GENERATED CLAIMS
    # --------------------------------------------------------

    if clean and GENERATED_CLAIMS_DIR.exists():

        print(
            "[DATASET] Removing existing generated claims..."
        )

        for child in GENERATED_CLAIMS_DIR.iterdir():

            if child.is_dir():

                shutil.rmtree(
                    child
                )

            elif child.is_file():

                child.unlink()

    # --------------------------------------------------------
    # GENERATE CLAIMS
    # --------------------------------------------------------

    generated_claims: list[
        dict[str, Any]
    ] = []

    for claim_number in range(
        1,
        count + 1,
    ):

        claim = build_claim(
            claim_number
        )

        save_claim_json(
            claim
        )

        create_claim_pdfs(
            claim
        )

        claim_dir = (
            GENERATED_CLAIMS_DIR
            / claim["claim_id"]
        )

        if not validate_claim_directory(
            claim_dir
        ):

            raise RuntimeError(
                "Generated claim failed "
                "validation: "
                f"{claim_dir}"
            )

        generated_claims.append(
            claim
        )

        patient_id = (
            claim.get(
                "patient",
                {},
            ).get(
                "patient_id",
                "",
            )
        )

        print(
            f"[DATASET] "
            f"{claim['claim_id']} "
            f"-> {patient_id}"
        )

    # --------------------------------------------------------
    # SUMMARY FILE
    # --------------------------------------------------------

    summary_file = (
        GENERATED_CLAIMS_DIR
        / "dataset_summary.json"
    )

    patient_counts: dict[
        str,
        int,
    ] = {}

    for claim in generated_claims:

        patient_id = (
            claim.get(
                "patient",
                {},
            ).get(
                "patient_id",
                "",
            )
        )

        patient_counts[
            patient_id
        ] = (
            patient_counts.get(
                patient_id,
                0,
            )
            + 1
        )

    summary = {

        "count": len(
            generated_claims
        ),

        "patient_count": len(
            patient_counts
        ),

        "patients": patient_counts,

        "generated_claim_documents": [

            "claim.json",

            "discharge_summary.pdf",

            "investigation_report.pdf",

            "bill.pdf",

        ],

        "policy_directory": str(
            MASTER_POLICY_DIR
        ),

        "patient_memory_test": {

            "enabled": True,

            "stable_patient_id_field": (
                "patient.patient_id"
            ),

            "claims_per_patient": (
                patient_counts
            ),

        },

    }

    summary_file.write_text(
        json.dumps(
            summary,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # --------------------------------------------------------
    # FINAL MESSAGE
    # --------------------------------------------------------

    print()
    print(
        "=" * 70
    )

    print(
        "DATASET GENERATION COMPLETED"
    )

    print(
        "=" * 70
    )

    print(
        f"Claims generated : "
        f"{len(generated_claims)}"
    )

    print(
        f"Patients used    : "
        f"{len(patient_counts)}"
    )

    print(
        f"Output directory : "
        f"{GENERATED_CLAIMS_DIR}"
    )

    print()

    print(
        "Patient memory test mapping:"
    )

    for patient_id, number in (
        sorted(
            patient_counts.items()
        )
    ):

        print(
            f"  {patient_id}: "
            f"{number} claim(s)"
        )

    print()

    print(
        "Policy PDFs remain in:"
    )

    print(
        f"  {MASTER_POLICY_DIR}"
    )

    print()

    return generated_claims


# ============================================================
# VERIFY DATASET
# ============================================================

def verify_dataset(
    count: int,
) -> None:
    """
    Verify the first few generated claims and demonstrate that
    multiple claims belong to the same patient.
    """

    print()
    print(
        "=" * 70
    )

    print(
        "DATASET VERIFICATION"
    )

    print(
        "=" * 70
    )

    # --------------------------------------------------------
    # First claim
    # --------------------------------------------------------

    first_claim = (
        GENERATED_CLAIMS_DIR
        / "CLM-2026-MH-00001"
    )

    first_json = (
        first_claim
        / "claim.json"
    )

    if first_json.exists():

        data = json.loads(
            first_json.read_text(
                encoding="utf-8"
            )
        )

        print(
            "First claim:"
        )

        print(
            f"  Claim ID : "
            f"{data.get('claim_id')}"
        )

        print(
            f"  Patient  : "
            f"{data.get('patient', {}).get('patient_id')}"
        )

        print(
            f"  PDFs     : "
            f"{len(list(first_claim.glob('*.pdf')))}"
        )

    # --------------------------------------------------------
    # Eleventh claim
    # --------------------------------------------------------
    #
    # With ten patients, claim 11 belongs to PAT-00001,
    # proving that patient memory can be tested.
    # --------------------------------------------------------

    if count >= 11:

        eleventh_claim = (
            GENERATED_CLAIMS_DIR
            / "CLM-2026-MH-00011"
        )

        eleventh_json = (
            eleventh_claim
            / "claim.json"
        )

        if eleventh_json.exists():

            data = json.loads(
                eleventh_json.read_text(
                    encoding="utf-8"
                )
            )

            print()

            print(
                "Eleventh claim:"
            )

            print(
                f"  Claim ID : "
                f"{data.get('claim_id')}"
            )

            print(
                f"  Patient  : "
                f"{data.get('patient', {}).get('patient_id')}"
            )

            print(
                f"  PDFs     : "
                f"{len(list(eleventh_claim.glob('*.pdf')))}"
            )

            first_patient = (
                json.loads(
                    first_json.read_text(
                        encoding="utf-8"
                    )
                )
                .get(
                    "patient",
                    {},
                )
                .get(
                    "patient_id"
                )
            )

            second_patient = (
                data.get(
                    "patient",
                    {},
                )
                .get(
                    "patient_id"
                )
            )

            print()

            if (
                first_patient
                == second_patient
            ):

                print(
                    "[PASS] "
                    "Claim 1 and Claim 11 "
                    "belong to the same patient."
                )

            else:

                print(
                    "[FAIL] "
                    "Stable patient assignment "
                    "is not working."
                )

    print()

    # --------------------------------------------------------
    # Check PDFs
    # --------------------------------------------------------

    pdf_errors = 0

    claim_directories = [

        path

        for path in (
            GENERATED_CLAIMS_DIR.iterdir()
        )

        if path.is_dir()

    ]

    for claim_dir in claim_directories:

        if not validate_claim_directory(
            claim_dir
        ):

            pdf_errors += 1

    if pdf_errors == 0:

        print(
            "[PASS] "
            "All generated claim directories "
            "contain claim.json and PDFs."
        )

    else:

        print(
            "[FAIL] "
            f"{pdf_errors} claim directories "
            "are missing required files."
        )

    print()


# ============================================================
# COMMAND-LINE INTERFACE
# ============================================================

def parse_args() -> argparse.Namespace:

    parser = argparse.ArgumentParser(
        description=(
            "Generate synthetic mediclaim "
            "claims with stable patient "
            "memory identities and claim PDFs."
        )
    )

    parser.add_argument(
        "--count",
        type=int,
        default=DEFAULT_COUNT,
        help=(
            "Number of claims to generate "
            f"(default: {DEFAULT_COUNT})"
        ),
    )

    parser.add_argument(
        "--no-clean",
        action="store_true",
        help=(
            "Do not delete existing generated "
            "claims before generation."
        ),
    )

    return parser.parse_args()


# ============================================================
# MAIN
# ============================================================

def main() -> None:

    args = parse_args()

    print()
    print(
        "=" * 70
    )

    print(
        "SYNTHETIC MEDICLAIM DATASET GENERATOR"
    )

    print(
        "=" * 70
    )

    print(
        f"Project directory : {BASE_DIR}"
    )

    print(
        f"Claims directory  : "
        f"{GENERATED_CLAIMS_DIR}"
    )

    print(
        f"Policy directory  : "
        f"{MASTER_POLICY_DIR}"
    )

    print(
        f"Requested claims  : "
        f"{args.count}"
    )

    print()

    if not REPORTLAB_AVAILABLE:

        raise RuntimeError(
            "reportlab is required because the "
            "application expects claim PDFs.\n\n"
            "Install it with:\n"
            "pip install reportlab"
        )

    generate_dataset(

        count=args.count,

        clean=(
            not args.no_clean
        ),

    )

    verify_dataset(
        args.count
    )


if __name__ == "__main__":

    main()
