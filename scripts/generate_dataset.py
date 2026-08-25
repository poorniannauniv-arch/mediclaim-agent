from __future__ import annotations

import json
import hashlib
import random
import shutil
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import Any


# ============================================================
# PROJECT ROOT
# ============================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT_DIR / "data"

CLAIMS_DIR = DATA_DIR / "claims"
DATASETS_DIR = DATA_DIR / "datasets"
POLICIES_DIR = DATA_DIR / "policies"
MEMORY_DIR = DATA_DIR / "memory"
RAG_DIR = DATA_DIR / "rag"
PDF_DIR = DATA_DIR / "pdf"
VECTOR_DIR = DATA_DIR / "vector_store"


# ============================================================
# CONFIGURATION
# ============================================================

RANDOM_SEED = 20260819

GENERATE_PDFS = False

NUMBER_OF_ADDITIONAL_CLAIMS = 10

random.seed(RANDOM_SEED)


# ============================================================
# UTILITIES
# ============================================================

def ensure_directories() -> None:
    directories = [
        DATA_DIR,
        CLAIMS_DIR,
        DATASETS_DIR,
        POLICIES_DIR,
        MEMORY_DIR,
        RAG_DIR,
        PDF_DIR,
        VECTOR_DIR,
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open(
        "w",
        encoding="utf-8",
    ) as file:
        file.write(content.strip() + "\n")


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False,
        )


def stable_id(value: str) -> str:
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()[:16]


def sanitize_for_dataset(value: str) -> str:
    return value.strip()


# ============================================================
# POLICY DATA
# ============================================================

POLICY_DOCUMENTS = [
    {
        "document_id": "POLICY-REF-001",
        "filename": "irdai_master_policy.txt",
        "policy_type": "INDIVIDUAL_HEALTH",
        "document_type": "MASTER_POLICY_REFERENCE",
        "title": "Health Insurance Master Policy Reference",
        "content": """
DOCUMENT ID: POLICY-REF-001

DOCUMENT TITLE:
Health Insurance Master Policy Reference

DOCUMENT TYPE:
INDIVIDUAL_HEALTH

DOCUMENT STATUS:
SYNTHETIC DEMONSTRATION REFERENCE

This document is a synthetic reference used for software testing.

============================================================
CLAIM ELIGIBILITY
============================================================

A claim shall be assessed against:

- Applicable policy schedule
- Policy terms and conditions
- Waiting periods
- Exclusions
- Available Sum Insured
- Medical necessity
- Supporting documentation

The final approved amount must not exceed the available Sum Insured.

============================================================
MEDICAL NECESSITY
============================================================

The treatment should be reasonably related to the documented diagnosis.

The adjudication process should consider:

- Diagnosis
- Procedure
- Investigations
- Treatment
- Length of stay
- Clinical documentation

============================================================
SUM INSURED
============================================================

Available Sum Insured:

Total Sum Insured - Previous Approved Utilisation

The adjudication engine must enforce the available Sum Insured
deterministically.

============================================================
WAITING PERIOD
============================================================

Specific illnesses and pre-existing diseases may have waiting periods.

The system must evaluate:

- Whether a PED exists
- Whether the current condition is related
- Policy duration
- Applicable waiting period

============================================================
ROOM RENT
============================================================

For the synthetic demonstration policy:

Room Rent Cap = 1% of Sum Insured per day.

Example:

Sum Insured = INR 500,000

Eligible Room Rent = INR 5,000/day

============================================================
NON-PAYABLE EXPENSES
============================================================

Items excluded by the applicable policy shall not be included in
the approved amount.

Examples may include:

- Food
- Attendant expenses
- Personal items
- Certain consumables
- Certain PPE
- Certain administrative charges

============================================================
FRAUD / ANOMALY
============================================================

Potential anomalies include:

- Unbundling
- Duplicate billing
- Timeline mismatch
- Clinical mismatch
- Excessive length of stay
- Unsupported charges

An anomaly does not automatically establish fraud.

============================================================
FINAL DECISION
============================================================

Possible outcomes:

APPROVED
PARTIAL_APPROVAL
REJECTED
QUERY_RAISED
""",
    },
    {
        "document_id": "POLICY-REF-002",
        "filename": "non_payable_items.txt",
        "policy_type": "INDIVIDUAL_HEALTH",
        "document_type": "NON_PAYABLE_ITEMS",
        "title": "Non-Payable Item Reference",
        "content": """
DOCUMENT ID: POLICY-REF-002

NON-PAYABLE ITEM REFERENCE

This is a synthetic demonstration reference.

Potential non-payable categories:

- FOOD
- ATTENDANT_CHARGES
- PERSONAL_ITEMS
- TELEPHONE
- TELEVISION
- PERSONAL_CARE
- CERTAIN_CONSUMABLES
- CERTAIN_PPE
- CERTAIN_SANITIZER
- CERTAIN_GLOVES

The actual policy wording must determine final admissibility.

The financial deduction must be calculated deterministically by the
rule engine.
""",
    },
    {
        "document_id": "POLICY-REF-003",
        "filename": "room_rent_rules.txt",
        "policy_type": "INDIVIDUAL_HEALTH",
        "document_type": "ROOM_RENT_RULES",
        "title": "Room Rent and Proportional Deduction Rules",
        "content": """
DOCUMENT ID: POLICY-REF-003

ROOM RENT RULES

Synthetic demonstration rule:

Room Rent Cap = 1% of Sum Insured per day.

Formula:

Eligible Room Rate =
Sum Insured * 0.01

Example:

Sum Insured = INR 500,000
Eligible Room Rate = INR 5,000/day

Where proportional deduction is applicable:

Proportional Factor =
Eligible Room Rate / Actual Room Rate

The rule engine must perform the calculation.

The LLM must not independently modify the calculated amount.
""",
    },
    {
        "document_id": "POLICY-REF-004",
        "filename": "waiting_period_rules.txt",
        "policy_type": "INDIVIDUAL_HEALTH",
        "document_type": "WAITING_PERIOD",
        "title": "Waiting Period Reference",
        "content": """
DOCUMENT ID: POLICY-REF-004

WAITING PERIOD REFERENCE

Synthetic demonstration:

PED Waiting Period = 36 months.

A PED should not automatically cause rejection.

The system must evaluate:

1. PED existence.
2. Current diagnosis.
3. Clinical relationship.
4. Policy duration.
5. Waiting period.

If the current claim is unrelated to the PED, the PED waiting period
may be marked NOT_APPLICABLE subject to policy wording and evidence.

If clinically related and the waiting period has not expired,
the system should flag WAITING_PERIOD_ACTIVE.
""",
    },
    {
        "document_id": "POLICY-REF-005",
        "filename": "policy_exclusions.txt",
        "policy_type": "INDIVIDUAL_HEALTH",
        "document_type": "EXCLUSIONS",
        "title": "Policy Exclusion Reference",
        "content": """
DOCUMENT ID: POLICY-REF-005

POLICY EXCLUSION REFERENCE

Synthetic demonstration reference.

Potential exclusions include:

- Cosmetic procedures without medical necessity.
- Experimental treatment where excluded.
- Non-medical personal expenses.
- Unrelated treatment.
- Unsupported expenses.
- Duplicate billing.
- Fraudulent or deliberately misrepresented claims.

Missing material documentation may result in:

QUERY_RAISED
""",
    },
]


def generate_policy_files() -> None:

    metadata = []

    for policy in POLICY_DOCUMENTS:

        path = POLICIES_DIR / policy["filename"]

        write_text(
            path,
            policy["content"],
        )

        metadata.append(
            {
                "document_id": policy["document_id"],
                "filename": policy["filename"],
                "policy_type": policy["policy_type"],
                "document_type": policy["document_type"],
                "title": policy["title"],
                "version": "DEMO-2026.1",
                "status": "SYNTHETIC",
            }
        )

    write_json(
        POLICIES_DIR / "policy_metadata.json",
        {
            "version": "DEMO-2026.1",
            "documents": metadata,
        },
    )

    rag_documents = []

    for policy in POLICY_DOCUMENTS:

        rag_documents.append(
            {
                "document_id": policy["document_id"],
                "text": policy["content"],
                "metadata": {
                    "policy_type": policy["policy_type"],
                    "document_type": policy["document_type"],
                    "version": "DEMO-2026.1",
                    "source": policy["filename"],
                },
            }
        )

    write_json(
        RAG_DIR / "policy_documents.json",
        rag_documents,
    )


# ============================================================
# CLAIM FACTORIES
# ============================================================

def claim_8921() -> dict[str, Any]:

    return {
        "claim_id": "CLM-2026-IN-8921",
        "patient_id": "PATIENT_AMIT_001",
        "patient_name": "Amit Kumar",

        "pii": {
            "aadhaar": "3847-1928-4829",
            "pan": "ABCDE1234F",
            "abha_id": "12-3456-7890-1234",
            "phone": "+91 9876543210",
            "address": "12 Example Street, Chennai, Tamil Nadu",
            "hospital_uhid": "UHID/2026/008921",
            "ipd_number": "IPD-2026-55821",
        },

        "policy": {
            "policy_number": "POLICY-DEMO-001",
            "policy_type": "INDIVIDUAL_HEALTH",
            "sum_insured": 500000.0,
            "used_sum_insured": 0.0,
            "policy_start_date": "2025-06-14",
            "policy_age_months": 14,
            "room_rent_cap_percent": 0.01,
            "ped_waiting_period_months": 36,
        },

        "medical": {
            "provisional_diagnosis": "Acute Cholecystitis",
            "final_diagnosis": "Acute Cholecystitis with symptomatic gallstones",
            "procedure": "Laparoscopic Cholecystectomy",
            "ped": [
                "Hypertension"
            ],
            "ped_declared_months_ago": 6,
            "claim_related_to_ped": False,
        },

        "admission": {
            "admission_date": "2026-08-15",
            "discharge_date": "2026-08-18",
            "length_of_stay_days": 3,
            "room_category": "Private Room",
            "room_rate_per_day": 8000.0,
        },

        "billing": {
            "currency": "INR",
            "total_bill": 121000.0,

            "line_items": [
                {
                    "line_id": "LI-001",
                    "name": "Room Charges",
                    "category": "ROOM",
                    "quantity": 3,
                    "unit_price": 8000.0,
                    "amount": 24000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-002",
                    "name": "Surgeon Fees",
                    "category": "SURGEON",
                    "quantity": 1,
                    "unit_price": 35000.0,
                    "amount": 35000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-003",
                    "name": "Anaesthesia",
                    "category": "ANAESTHESIA",
                    "quantity": 1,
                    "unit_price": 8000.0,
                    "amount": 8000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-004",
                    "name": "Operation Theatre",
                    "category": "OT",
                    "quantity": 1,
                    "unit_price": 12000.0,
                    "amount": 12000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-005",
                    "name": "Diagnostics",
                    "category": "DIAGNOSTICS",
                    "quantity": 1,
                    "unit_price": 15000.0,
                    "amount": 15000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-006",
                    "name": "Laparoscopic Cholecystectomy",
                    "category": "PROCEDURE",
                    "quantity": 1,
                    "unit_price": 14000.0,
                    "amount": 14000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-007",
                    "name": "Surgical Gloves",
                    "category": "CONSUMABLE",
                    "quantity": 1,
                    "unit_price": 4000.0,
                    "amount": 4000.0,
                    "payable": False,
                },
                {
                    "line_id": "LI-008",
                    "name": "PPE Kit",
                    "category": "CONSUMABLE",
                    "quantity": 1,
                    "unit_price": 4000.0,
                    "amount": 4000.0,
                    "payable": False,
                },
                {
                    "line_id": "LI-009",
                    "name": "Sanitizer",
                    "category": "CONSUMABLE",
                    "quantity": 1,
                    "unit_price": 4000.0,
                    "amount": 4000.0,
                    "payable": False,
                },
                {
                    "line_id": "LI-010",
                    "name": "Food Charges",
                    "category": "NON_MEDICAL",
                    "quantity": 1,
                    "unit_price": 1000.0,
                    "amount": 1000.0,
                    "payable": False,
                },
            ],
        },

        "investigations": [
            {
                "test_id": "LAB-001",
                "name": "Complete Blood Count",
                "date": "2026-08-15",
                "finding": "Elevated WBC",
            },
            {
                "test_id": "IMG-001",
                "name": "Ultrasound Abdomen",
                "date": "2026-08-15",
                "finding": "Gallstones with inflammatory changes",
            },
            {
                "test_id": "LAB-002",
                "name": "Liver Function Test",
                "date": "2026-08-15",
                "finding": "Mildly abnormal liver enzymes",
            },
        ],

        "expected_test_behavior": {
            "claim_status": "PARTIAL_APPROVAL",
            "fraud_risk": "LOW",
            "timeline_anomaly": False,
            "unbundling_anomaly": False,
            "ped_waiting_period_block": False,
        },
    }


def claim_8922() -> dict[str, Any]:

    return {
        "claim_id": "CLM-2026-IN-8922",
        "patient_id": "PATIENT_PRIYA_002",
        "patient_name": "Priya Sharma",

        "pii": {
            "aadhaar": "5678-1234-9012",
            "pan": "XYZAB5678C",
            "abha_id": "22-4567-8901-2345",
            "phone": "+91 9988776655",
            "address": "45 Example Avenue, Chennai, Tamil Nadu",
            "hospital_uhid": "UHID/2026/009922",
            "ipd_number": "IPD-2026-66221",
        },

        "policy": {
            "policy_number": "POLICY-DEMO-002",
            "policy_type": "INDIVIDUAL_HEALTH",
            "sum_insured": 300000.0,
            "used_sum_insured": 0.0,
            "policy_start_date": "2024-04-01",
            "policy_age_months": 28,
            "room_rent_cap_percent": 0.01,
            "ped_waiting_period_months": 36,
        },

        "medical": {
            "provisional_diagnosis": "Acute Appendicitis",
            "final_diagnosis": "Acute Appendicitis",
            "procedure": "Appendectomy",
            "ped": [
                "Type-2 Diabetes"
            ],
            "ped_declared_months_ago": 18,
            "claim_related_to_ped": False,
        },

        "admission": {
            "admission_date": "2026-08-18",
            "discharge_date": "2026-08-20",
            "length_of_stay_days": 2,
            "room_category": "Private Room",
            "room_rate_per_day": 10000.0,
        },

        "billing": {
            "currency": "INR",
            "total_bill": 109000.0,

            "line_items": [
                {
                    "line_id": "LI-201",
                    "name": "Room Charges",
                    "category": "ROOM",
                    "quantity": 2,
                    "unit_price": 10000.0,
                    "amount": 20000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-202",
                    "name": "Surgeon Fees",
                    "category": "SURGEON",
                    "quantity": 1,
                    "unit_price": 30000.0,
                    "amount": 30000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-203",
                    "name": "Operation Theatre",
                    "category": "OT",
                    "quantity": 1,
                    "unit_price": 10000.0,
                    "amount": 10000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-204",
                    "name": "Appendectomy",
                    "category": "PROCEDURE",
                    "quantity": 1,
                    "unit_price": 25000.0,
                    "amount": 25000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-205",
                    "name": "Surgical Tray",
                    "category": "PROCEDURE_COMPONENT",
                    "quantity": 1,
                    "unit_price": 8000.0,
                    "amount": 8000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-206",
                    "name": "Surgical Instrument Usage",
                    "category": "PROCEDURE_COMPONENT",
                    "quantity": 1,
                    "unit_price": 7000.0,
                    "amount": 7000.0,
                    "payable": True,
                },
                {
                    "line_id": "LI-207",
                    "name": "Disposable Surgical Items",
                    "category": "CONSUMABLE",
                    "quantity": 1,
                    "unit_price": 5000.0,
                    "amount": 5000.0,
                    "payable": False,
                },
                {
                    "line_id": "LI-208",
                    "name": "Food Charges",
                    "category": "NON_MEDICAL",
                    "quantity": 1,
                    "unit_price": 2000.0,
                    "amount": 2000.0,
                    "payable": False,
                },
                {
                    "line_id": "LI-209",
                    "name": "Attendant Charges",
                    "category": "NON_MEDICAL",
                    "quantity": 1,
                    "unit_price": 2000.0,
                    "amount": 2000.0,
                    "payable": False,
                },
            ],
        },

        "investigations": [
            {
                "test_id": "LAB-201",
                "name": "Complete Blood Count",
                "date": "2026-08-17",
                "finding": "Elevated WBC",
            },
            {
                "test_id": "IMG-201",
                "name": "Ultrasound Abdomen",
                "date": "2026-08-17",
                "finding": "Acute appendicitis",
            },
        ],

        "expected_test_behavior": {
            "claim_status": "QUERY_RAISED",
            "fraud_risk": "MEDIUM",
            "timeline_anomaly": True,
            "unbundling_anomaly": True,
            "ped_waiting_period_block": False,
        },
    }


# ============================================================
# GENERATED CLAIMS
# ============================================================

FIRST_NAMES = [
    "Rahul",
    "Neha",
    "Arjun",
    "Kavya",
    "Rohan",
    "Meera",
    "Vikram",
    "Ananya",
    "Sanjay",
    "Divya",
]

LAST_NAMES = [
    "Sharma",
    "Kumar",
    "Iyer",
    "Patel",
    "Reddy",
    "Nair",
    "Gupta",
    "Mehta",
]


PROCEDURES = [
    (
        "Acute Appendicitis",
        "Appendectomy",
    ),
    (
        "Acute Cholecystitis",
        "Laparoscopic Cholecystectomy",
    ),
    (
        "Inguinal Hernia",
        "Laparoscopic Hernia Repair",
    ),
    (
        "Cataract",
        "Cataract Surgery",
    ),
    (
        "Renal Calculus",
        "Ureteroscopy",
    ),
]


def generate_additional_claim(index: int) -> dict[str, Any]:

    first = FIRST_NAMES[index % len(FIRST_NAMES)]
    last = LAST_NAMES[index % len(LAST_NAMES)]

    patient_name = f"{first} {last}"

    claim_number = 9000 + index

    claim_id = f"CLM-2026-IN-{claim_number}"

    patient_id = f"PATIENT_SYN_{index:03d}"

    diagnosis, procedure = PROCEDURES[
        index % len(PROCEDURES)
    ]

    sum_insured = random.choice(
        [
            300000,
            500000,
            750000,
            1000000,
        ]
    )

    room_cap = sum_insured * 0.01

    room_rate = random.choice(
        [
            room_cap,
            room_cap * 1.25,
            room_cap * 1.5,
            room_cap * 2,
        ]
    )

    room_days = random.choice([2, 3, 4, 5])

    surgeon_fee = random.choice(
        [
            15000,
            20000,
            25000,
            30000,
            40000,
        ]
    )

    diagnostics = random.choice(
        [
            5000,
            7500,
            10000,
            15000,
        ]
    )

    procedure_amount = random.choice(
        [
            20000,
            25000,
            30000,
            35000,
        ]
    )

    consumables = random.choice(
        [
            0,
            3000,
            5000,
            8000,
        ]
    )

    food = random.choice(
        [
            0,
            500,
            1000,
            1500,
        ]
    )

    total_bill = (
        room_rate * room_days
        + surgeon_fee
        + diagnostics
        + procedure_amount
        + consumables
        + food
    )

    admission = date(2026, 8, 1) + timedelta(
        days=index
    )

    discharge = admission + timedelta(
        days=room_days
    )

    ped = random.choice(
        [
            "Hypertension",
            "Type-2 Diabetes",
            "None",
        ]
    )

    claim_related_to_ped = False

    if ped != "None":
        claim_related_to_ped = False

    line_items = [
        {
            "line_id": f"{claim_number}-001",
            "name": "Room Charges",
            "category": "ROOM",
            "quantity": room_days,
            "unit_price": room_rate,
            "amount": room_rate * room_days,
            "payable": True,
        },
        {
            "line_id": f"{claim_number}-002",
            "name": "Surgeon Fees",
            "category": "SURGEON",
            "quantity": 1,
            "unit_price": surgeon_fee,
            "amount": surgeon_fee,
            "payable": True,
        },
        {
            "line_id": f"{claim_number}-003",
            "name": "Diagnostics",
            "category": "DIAGNOSTICS",
            "quantity": 1,
            "unit_price": diagnostics,
            "amount": diagnostics,
            "payable": True,
        },
        {
            "line_id": f"{claim_number}-004",
            "name": procedure,
            "category": "PROCEDURE",
            "quantity": 1,
            "unit_price": procedure_amount,
            "amount": procedure_amount,
            "payable": True,
        },
    ]

    if consumables > 0:
        line_items.append(
            {
                "line_id": f"{claim_number}-005",
                "name": "Hospital Consumables",
                "category": "CONSUMABLE",
                "quantity": 1,
                "unit_price": consumables,
                "amount": consumables,
                "payable": False,
            }
        )

    if food > 0:
        line_items.append(
            {
                "line_id": f"{claim_number}-006",
                "name": "Food Charges",
                "category": "NON_MEDICAL",
                "quantity": 1,
                "unit_price": food,
                "amount": food,
                "payable": False,
            }
        )

    investigations = [
        {
            "test_id": f"{claim_number}-LAB",
            "name": "CBC",
            "date": admission.isoformat(),
            "finding": "Routine investigation",
        }
    ]

    return {
        "claim_id": claim_id,
        "patient_id": patient_id,
        "patient_name": patient_name,

        "pii": {
            "aadhaar": f"XXXX-XXXX-{1000 + index:04d}",
            "pan": f"TESTX{1000 + index}A",
            "abha_id": f"00-0000-{index:04d}-0000",
            "phone": f"+91990000{index:04d}",
            "address": f"Synthetic Address {index}, Chennai, Tamil Nadu",
            "hospital_uhid": f"UHID/2026/{claim_number}",
            "ipd_number": f"IPD-2026-{claim_number}",
        },

        "policy": {
            "policy_number": f"POLICY-SYN-{index:04d}",
            "policy_type": "INDIVIDUAL_HEALTH",
            "sum_insured": float(sum_insured),
            "used_sum_insured": 0.0,
            "policy_start_date": "2025-01-01",
            "policy_age_months": random.choice(
                [8, 12, 18, 24, 36, 48]
            ),
            "room_rent_cap_percent": 0.01,
            "ped_waiting_period_months": 36,
        },

        "medical": {
            "provisional_diagnosis": diagnosis,
            "final_diagnosis": diagnosis,
            "procedure": procedure,
            "ped": [] if ped == "None" else [ped],
            "ped_declared_months_ago": 12,
            "claim_related_to_ped": claim_related_to_ped,
        },

        "admission": {
            "admission_date": admission.isoformat(),
            "discharge_date": discharge.isoformat(),
            "length_of_stay_days": room_days,
            "room_category": "Private Room",
            "room_rate_per_day": room_rate,
        },

        "billing": {
            "currency": "INR",
            "total_bill": round(total_bill, 2),
            "line_items": line_items,
        },

        "investigations": investigations,

        "expected_test_behavior": {
            "claim_status": "AUTO_EVALUATE",
            "fraud_risk": "LOW",
            "timeline_anomaly": False,
            "unbundling_anomaly": False,
            "ped_waiting_period_block": False,
        },
    }


def generate_claims() -> list[dict[str, Any]]:

    claims = [
        claim_8921(),
        claim_8922(),
    ]

    for index in range(
        1,
        NUMBER_OF_ADDITIONAL_CLAIMS + 1,
    ):
        claims.append(
            generate_additional_claim(index)
        )

    return claims


# ============================================================
# DOCUMENT GENERATION
# ============================================================

def build_discharge_summary(claim: dict[str, Any]) -> str:

    p = claim["pii"]
    m = claim["medical"]
    a = claim["admission"]

    return f"""
HOSPITAL DISCHARGE SUMMARY

HOSPITAL:
Synthetic General Hospital

PATIENT INFORMATION
-------------------

Patient Name: {claim["patient_name"]}

Aadhaar: {p["aadhaar"]}

PAN: {p["pan"]}

ABHA ID: {p["abha_id"]}

Phone: {p["phone"]}

Address: {p["address"]}

Hospital UHID: {p["hospital_uhid"]}

IPD Number: {p["ipd_number"]}


ADMISSION INFORMATION
---------------------

Admission Date: {a["admission_date"]}

Discharge Date: {a["discharge_date"]}

Length of Stay: {a["length_of_stay_days"]} days

Room Category: {a["room_category"]}

Room Rate: INR {a["room_rate_per_day"]:.2f}/day


CLINICAL INFORMATION
---------------------

Provisional Diagnosis:
{m["provisional_diagnosis"]}

Final Diagnosis:
{m["final_diagnosis"]}

Procedure:
{m["procedure"]}


MEDICAL HISTORY
---------------

Declared Pre-Existing Diseases:

{", ".join(m["ped"]) if m["ped"] else "None documented."}


CLINICAL COURSE
---------------

Patient presented with symptoms consistent with the documented
diagnosis.

The patient underwent appropriate clinical evaluation.

The documented procedure was performed.

Post-operative recovery was satisfactory.

The patient was discharged in stable condition.
"""


def build_investigation_report(
    claim: dict[str, Any]
) -> str:

    p = claim["pii"]

    investigations = claim["investigations"]

    lines = [
        "HOSPITAL INVESTIGATION REPORT",
        "",
        f"Patient Name: {claim['patient_name']}",
        f"UHID: {p['hospital_uhid']}",
        f"IPD: {p['ipd_number']}",
        "",
        "INVESTIGATIONS",
        "=============",
    ]

    for test in investigations:

        lines.extend(
            [
                "",
                f"Test ID: {test['test_id']}",
                f"Investigation: {test['name']}",
                f"Date: {test['date']}",
                f"Finding: {test['finding']}",
            ]
        )

    return "\n".join(lines)


def build_bill(claim: dict[str, Any]) -> str:

    billing = claim["billing"]

    lines = [
        "HOSPITAL ITEMISED BILL",
        "",
        f"Claim ID: {claim['claim_id']}",
        f"Patient: {claim['patient_name']}",
        "",
        "=" * 80,
        f"{'ITEM':35} {'QTY':>8} {'RATE':>15} {'AMOUNT':>15}",
        "=" * 80,
    ]

    for item in billing["line_items"]:

        lines.append(
            f"{item['name'][:35]:35} "
            f"{item['quantity']:>8} "
            f"{item['unit_price']:>15.2f} "
            f"{item['amount']:>15.2f}"
        )

    lines.extend(
        [
            "=" * 80,
            f"{'TOTAL':35} {'':>8} {'':>15} "
            f"{billing['total_bill']:>15.2f}",
            "=" * 80,
        ]
    )

    return "\n".join(lines)


def build_patient_document(
    claim: dict[str, Any]
) -> str:

    p = claim["policy"]
    m = claim["medical"]

    return f"""
PATIENT POLICY AND MEDICAL HISTORY

Patient:
{claim["patient_name"]}

Policy Number:
{p["policy_number"]}

Policy Type:
{p["policy_type"]}

Sum Insured:
INR {p["sum_insured"]:.2f}

Previously Utilised Sum Insured:
INR {p["used_sum_insured"]:.2f}

Policy Age:
{p["policy_age_months"]} months

Room Rent Cap:
{p["room_rent_cap_percent"] * 100:.2f}%

PED Waiting Period:
{p["ped_waiting_period_months"]} months

Declared PED:
{", ".join(m["ped"]) if m["ped"] else "None"}

Current Diagnosis:
{m["final_diagnosis"]}

Current Procedure:
{m["procedure"]}

Claim Related To PED:
{"YES" if m["claim_related_to_ped"] else "NO"}
"""


def generate_claim_documents(
    claim: dict[str, Any]
) -> None:

    claim_dir = CLAIMS_DIR / claim["claim_id"]

    claim_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    write_json(
        claim_dir / "claim.json",
        claim,
    )

    write_text(
        claim_dir / "discharge_summary.txt",
        build_discharge_summary(claim),
    )

    write_text(
        claim_dir / "investigation_report.txt",
        build_investigation_report(claim),
    )

    write_text(
        claim_dir / "estimation_bill.txt",
        build_bill(claim),
    )

    write_text(
        claim_dir / "patient_documents.txt",
        build_patient_document(claim),
    )

    documents = [
        {
            "document_id": stable_id(
                claim["claim_id"] + "-DISCHARGE"
            ),
            "claim_id": claim["claim_id"],
            "document_type": "DISCHARGE_SUMMARY",
            "filename": "discharge_summary.txt",
            "path": str(
                claim_dir /
                "discharge_summary.txt"
            ),
        },
        {
            "document_id": stable_id(
                claim["claim_id"] + "-INVESTIGATION"
            ),
            "claim_id": claim["claim_id"],
            "document_type": "INVESTIGATION_REPORT",
            "filename": "investigation_report.txt",
            "path": str(
                claim_dir /
                "investigation_report.txt"
            ),
        },
        {
            "document_id": stable_id(
                claim["claim_id"] + "-BILL"
            ),
            "claim_id": claim["claim_id"],
            "document_type": "ITEMISED_BILL",
            "filename": "estimation_bill.txt",
            "path": str(
                claim_dir /
                "estimation_bill.txt"
            ),
        },
        {
            "document_id": stable_id(
                claim["claim_id"] + "-PATIENT"
            ),
            "claim_id": claim["claim_id"],
            "document_type": "PATIENT_POLICY_DOCUMENT",
            "filename": "patient_documents.txt",
            "path": str(
                claim_dir /
                "patient_documents.txt"
            ),
        },
    ]

    write_json(
        claim_dir / "claim_documents.json",
        documents,
    )

    write_json(
        claim_dir / "source_metadata.json",
        {
            "claim_id": claim["claim_id"],
            "generated_at": datetime.utcnow().isoformat(),
            "generator_version": "1.0.0",
            "dataset_type": "SYNTHETIC",
            "documents": documents,
        },
    )


# ============================================================
# DATASET VIEWS
# ============================================================

def generate_dataset_views(
    claims: list[dict[str, Any]]
) -> None:

    claims_master = []

    line_items = []

    diagnostics = []

    patient_history = []

    fraud_features = []

    policy_context = []

    for claim in claims:

        policy = claim["policy"]
        medical = claim["medical"]
        admission = claim["admission"]
        billing = claim["billing"]

        claims_master.append(
            {
                "claim_id": claim["claim_id"],
                "patient_id": claim["patient_id"],
                "patient_name": claim["patient_name"],
                "policy_number": policy["policy_number"],
                "policy_type": policy["policy_type"],
                "sum_insured": policy["sum_insured"],
                "used_sum_insured": policy[
                    "used_sum_insured"
                ],
                "available_sum_insured": (
                    policy["sum_insured"]
                    - policy["used_sum_insured"]
                ),
                "diagnosis": medical[
                    "final_diagnosis"
                ],
                "procedure": medical[
                    "procedure"
                ],
                "admission_date": admission[
                    "admission_date"
                ],
                "discharge_date": admission[
                    "discharge_date"
                ],
                "room_rate_per_day": admission[
                    "room_rate_per_day"
                ],
                "room_rent_cap_percent": policy[
                    "room_rent_cap_percent"
                ],
                "requested_amount": billing[
                    "total_bill"
                ],
            }
        )

        for item in billing["line_items"]:

            line_items.append(
                {
                    "claim_id": claim["claim_id"],
                    **item,
                }
            )

        for test in claim["investigations"]:

            diagnostics.append(
                {
                    "claim_id": claim["claim_id"],
                    **test,
                }
            )

        ped_list = medical["ped"]

        patient_history.append(
            {
                "patient_id": claim["patient_id"],
                "patient_name": claim["patient_name"],
                "claim_id": claim["claim_id"],
                "declared_peds": ped_list,
                "policy_number": policy["policy_number"],
                "policy_age_months": policy[
                    "policy_age_months"
                ],
                "sum_insured": policy[
                    "sum_insured"
                ],
                "used_sum_insured": policy[
                    "used_sum_insured"
                ],
                "current_diagnosis": medical[
                    "final_diagnosis"
                ],
                "claim_related_to_ped": medical[
                    "claim_related_to_ped"
                ],
            }
        )

        fraud_features.append(
            {
                "claim_id": claim["claim_id"],
                "potential_unbundling": detect_unbundling(
                    claim
                ),
                "timeline_mismatch": detect_timeline_mismatch(
                    claim
                ),
                "duplicate_bill_indicator": False,
                "clinical_mismatch_indicator": False,
                "non_medical_amount": calculate_non_medical(
                    claim
                ),
            }
        )

        policy_context.append(
            {
                "claim_id": claim["claim_id"],
                "policy_type": policy["policy_type"],
                "sum_insured": policy["sum_insured"],
                "available_sum_insured": (
                    policy["sum_insured"]
                    - policy["used_sum_insured"]
                ),
                "room_rent_cap_percent": policy[
                    "room_rent_cap_percent"
                ],
                "ped_waiting_period_months": policy[
                    "ped_waiting_period_months"
                ],
            }
        )

    write_json(
        DATASETS_DIR / "claims_master.json",
        claims_master,
    )

    write_json(
        DATASETS_DIR / "claims_line_items.json",
        line_items,
    )

    write_json(
        DATASETS_DIR / "claims_diagnostics.json",
        diagnostics,
    )

    write_json(
        DATASETS_DIR / "claims_patient_history.json",
        patient_history,
    )

    write_json(
        DATASETS_DIR / "claims_fraud_features.json",
        fraud_features,
    )

    write_json(
        DATASETS_DIR / "claims_policy_context.json",
        policy_context,
    )


# ============================================================
# FRAUD FEATURE ENGINE
# ============================================================

def detect_unbundling(
    claim: dict[str, Any]
) -> bool:

    items = claim["billing"]["line_items"]

    procedure_items = [
        item
        for item in items
        if item["category"] == "PROCEDURE"
    ]

    component_items = [
        item
        for item in items
        if item["category"] == "PROCEDURE_COMPONENT"
    ]

    return bool(
        procedure_items
        and component_items
    )


def detect_timeline_mismatch(
    claim: dict[str, Any]
) -> bool:

    admission_date = datetime.strptime(
        claim["admission"]["admission_date"],
        "%Y-%m-%d",
    ).date()

    for test in claim["investigations"]:

        test_date = datetime.strptime(
            test["date"],
            "%Y-%m-%d",
        ).date()

        if test_date < admission_date:

            return True

    return False


def calculate_non_medical(
    claim: dict[str, Any]
) -> float:

    total = 0.0

    for item in claim["billing"]["line_items"]:

        if item["category"] in {
            "NON_MEDICAL",
            "CONSUMABLE",
        }:

            total += float(
                item["amount"]
            )

    return round(total, 2)


# ============================================================
# MEM0 INITIAL STATE DATA
# ============================================================

def generate_memory_dataset(
    claims: list[dict[str, Any]]
) -> None:

    patients: dict[str, dict[str, Any]] = {}

    for claim in claims:

        patient_id = claim["patient_id"]

        if patient_id not in patients:

            patients[patient_id] = {
                "user_id": patient_id,
                "patient_identifier": patient_id,
                "profile": {
                    "declared_peds": [],
                    "policy_numbers": [],
                    "known_diagnoses": [],
                    "prior_claims": [],
                    "total_claim_amount": 0.0,
                    "approved_amount": 0.0,
                },
                "claim_history": [],
            }

        profile = patients[
            patient_id
        ]["profile"]

        for ped in claim["medical"]["ped"]:

            if ped not in profile[
                "declared_peds"
            ]:

                profile[
                    "declared_peds"
                ].append(ped)

        policy_number = claim[
            "policy"
        ]["policy_number"]

        if policy_number not in profile[
            "policy_numbers"
        ]:

            profile[
                "policy_numbers"
            ].append(policy_number)

        diagnosis = claim[
            "medical"
        ]["final_diagnosis"]

        if diagnosis not in profile[
            "known_diagnoses"
        ]:

            profile[
                "known_diagnoses"
            ].append(diagnosis)

        amount = float(
            claim["billing"]["total_bill"]
        )

        profile[
            "total_claim_amount"
        ] += amount

        patients[
            patient_id
        ]["claim_history"].append(
            {
                "claim_id": claim["claim_id"],
                "diagnosis": diagnosis,
                "procedure": claim[
                    "medical"
                ]["procedure"],
                "requested_amount": amount,
                "admission_date": claim[
                    "admission"
                ]["admission_date"],
            }
        )

    write_json(
        MEMORY_DIR / "patient_claim_history.json",
        list(patients.values()),
    )


# ============================================================
# APP.PY COMPATIBILITY DATASET
# ============================================================

def generate_app_compatible_dataset(
    claims: list[dict[str, Any]]
) -> None:

    # This is deliberately kept at:
    #
    # data/synthetic_claims.json
    #
    # because the earlier app.py expects this file.

    app_claims = []

    for claim in claims:

        app_claims.append(
            {
                "claim_id": claim["claim_id"],
                "patient_id": claim["patient_id"],
                "patient_name": claim[
                    "patient_name"
                ],

                "aadhaar": claim[
                    "pii"
                ]["aadhaar"],

                "pan": claim[
                    "pii"
                ]["pan"],

                "abha_id": claim[
                    "pii"
                ]["abha_id"],

                "phone": claim[
                    "pii"
                ]["phone"],

                "policy_type": claim[
                    "policy"
                ]["policy_type"],

                "policy_number": claim[
                    "policy"
                ]["policy_number"],

                "sum_insured": claim[
                    "policy"
                ]["sum_insured"],

                "used_sum_insured": claim[
                    "policy"
                ]["used_sum_insured"],

                "available_sum_insured": (
                    claim["policy"]["sum_insured"]
                    - claim["policy"][
                        "used_sum_insured"
                    ]
                ),

                "policy_age_months": claim[
                    "policy"
                ]["policy_age_months"],

                "ped_waiting_period_months": claim[
                    "policy"
                ]["ped_waiting_period_months"],

                "room_rent_cap_percent": claim[
                    "policy"
                ]["room_rent_cap_percent"],

                "diagnosis": claim[
                    "medical"
                ]["final_diagnosis"],

                "procedure": claim[
                    "medical"
                ]["procedure"],

                "ped": claim[
                    "medical"
                ]["ped"],

                "claim_related_to_ped": claim[
                    "medical"
                ]["claim_related_to_ped"],

                "admission_date": claim[
                    "admission"
                ]["admission_date"],

                "discharge_date": claim[
                    "admission"
                ]["discharge_date"],

                "length_of_stay_days": claim[
                    "admission"
                ]["length_of_stay_days"],

                "room_rate": claim[
                    "admission"
                ]["room_rate_per_day"],

                "room_days": claim[
                    "admission"
                ]["length_of_stay_days"],

                "total_bill": claim[
                    "billing"
                ]["total_bill"],

                "bill_items": claim[
                    "billing"
                ]["line_items"],

                "diagnostic_tests": claim[
                    "investigations"
                ],

                "documents_path": str(
                    CLAIMS_DIR
                    / claim["claim_id"]
                ),

                "raw_document": build_discharge_summary(
                    claim
                ),
            }
        )

    write_json(
        DATA_DIR / "synthetic_claims.json",
        app_claims,
    )


# ============================================================
# DATASET MANIFEST
# ============================================================

def generate_manifest(
    claims: list[dict[str, Any]]
) -> None:

    manifest = {
        "dataset_name": (
            "Autonomous Cashless Mediclaim "
            "Pre-Auth & TPA Fraud Detection Dataset"
        ),
        "version": "1.0.0",
        "generated_at": datetime.utcnow().isoformat(),
        "dataset_type": "SYNTHETIC",
        "random_seed": RANDOM_SEED,

        "claim_count": len(claims),

        "files": {
            "app_compatible_claims":
                "data/synthetic_claims.json",

            "claim_master":
                "data/datasets/claims_master.json",

            "line_items":
                "data/datasets/claims_line_items.json",

            "diagnostics":
                "data/datasets/claims_diagnostics.json",

            "patient_history":
                "data/datasets/claims_patient_history.json",

            "fraud_features":
                "data/datasets/claims_fraud_features.json",

            "policy_context":
                "data/datasets/claims_policy_context.json",

            "memory":
                "data/memory/patient_claim_history.json",

            "rag_documents":
                "data/rag/policy_documents.json",

            "policy_metadata":
                "data/policies/policy_metadata.json",
        },

        "claims": [
            {
                "claim_id": claim["claim_id"],
                "patient_id": claim["patient_id"],
                "documents_path": (
                    f"data/claims/"
                    f"{claim['claim_id']}"
                ),
            }
            for claim in claims
        ],
    }

    write_json(
        DATA_DIR / "dataset_manifest.json",
        manifest,
    )


# ============================================================
# OPTIONAL PDF GENERATION
# ============================================================

def generate_pdf_from_text(
    text: str,
    output_path: Path,
) -> None:

    try:

        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import (
            SimpleDocTemplate,
            Paragraph,
            Spacer,
        )

    except ImportError:

        print(
            "[PDF] reportlab not installed. "
            "Skipping PDF generation."
        )

        return

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    document = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
    )

    styles = getSampleStyleSheet()

    story = []

    for paragraph in text.split("\n"):

        if paragraph.strip():

            story.append(
                Paragraph(
                    paragraph.replace(
                        "&",
                        "&amp;",
                    ),
                    styles["BodyText"],
                )
            )

        story.append(
            Spacer(
                1,
                4,
            )
        )

    document.build(story)


def generate_pdfs(
    claims: list[dict[str, Any]]
) -> None:

    if not GENERATE_PDFS:
        return

    for claim in claims:

        claim_pdf_dir = (
            PDF_DIR / claim["claim_id"]
        )

        generate_pdf_from_text(
            build_discharge_summary(
                claim
            ),
            claim_pdf_dir /
            "discharge_summary.pdf",
        )

        generate_pdf_from_text(
            build_investigation_report(
                claim
            ),
            claim_pdf_dir /
            "investigation_report.pdf",
        )

        generate_pdf_from_text(
            build_bill(
                claim
            ),
            claim_pdf_dir /
            "estimation_bill.pdf",
        )

        generate_pdf_from_text(
            build_patient_document(
                claim
            ),
            claim_pdf_dir /
            "patient_documents.pdf",
        )


# ============================================================
# VALIDATION
# ============================================================

def validate_dataset(
    claims: list[dict[str, Any]]
) -> None:

    assert len(claims) >= 2

    claim_ids = set()

    for claim in claims:

        claim_id = claim["claim_id"]

        assert claim_id not in claim_ids

        claim_ids.add(claim_id)

        assert claim["policy"][
            "sum_insured"
        ] > 0

        assert claim["billing"][
            "total_bill"
        ] > 0

        line_total = sum(
            float(item["amount"])
            for item in claim[
                "billing"
            ]["line_items"]
        )

        stated_total = float(
            claim["billing"][
                "total_bill"
            ]
        )

        if abs(
            line_total - stated_total
        ) > 0.01:

            raise ValueError(
                f"Bill reconciliation failed "
                f"for {claim_id}: "
                f"line total={line_total}, "
                f"stated total={stated_total}"
            )

        available_si = (
            claim["policy"][
                "sum_insured"
            ]
            -
            claim["policy"][
                "used_sum_insured"
            ]
        )

        assert available_si >= 0

        admission_date = datetime.strptime(
            claim["admission"][
                "admission_date"
            ],
            "%Y-%m-%d",
        )

        discharge_date = datetime.strptime(
            claim["admission"][
                "discharge_date"
            ],
            "%Y-%m-%d",
        )

        assert discharge_date >= admission_date

    print(
        f"[VALIDATION] "
        f"{len(claims)} claims validated."
    )


# ============================================================
# MAIN
# ============================================================

def main() -> None:

    print()
    print("=" * 72)
    print(
        "AUTONOMOUS MEDICLAIM DATASET GENERATOR"
    )
    print("=" * 72)

    ensure_directories()

    print(
        "[1/8] Generating policy reference data..."
    )

    generate_policy_files()

    print(
        "[2/8] Generating synthetic claims..."
    )

    claims = generate_claims()

    print(
        f"[INFO] Generated {len(claims)} claims."
    )

    print(
        "[3/8] Generating claim documents..."
    )

    for claim in claims:

        generate_claim_documents(
            claim
        )

    print(
        "[4/8] Generating normalized datasets..."
    )

    generate_dataset_views(
        claims
    )

    print(
        "[5/8] Generating Mem0 patient history..."
    )

    generate_memory_dataset(
        claims
    )

    print(
        "[6/8] Generating app.py compatible dataset..."
    )

    generate_app_compatible_dataset(
        claims
    )

    print(
        "[7/8] Generating dataset manifest..."
    )

    generate_manifest(
        claims
    )

    print(
        "[8/8] Validating dataset..."
    )

    validate_dataset(
        claims
    )

    generate_pdfs(
        claims
    )

    print()
    print("=" * 72)
    print("DATASET GENERATION COMPLETE")
    print("=" * 72)

    print()
    print(
        "Primary app.py dataset:"
    )

    print(
        DATA_DIR /
        "synthetic_claims.json"
    )

    print()
    print(
        "Claims:"
    )

    print(
        CLAIMS_DIR
    )

    print()
    print(
        "Policy/RAG documents:"
    )

    print(
        POLICIES_DIR
    )

    print()
    print(
        "Normalized datasets:"
    )

    print(
        DATASETS_DIR
    )

    print()
    print(
        "Mem0 initialization dataset:"
    )

    print(
        MEMORY_DIR /
        "patient_claim_history.json"
    )

    print()
    print(
        "Manifest:"
    )

    print(
        DATA_DIR /
        "dataset_manifest.json"
    )

    print()


if __name__ == "__main__":
    main()