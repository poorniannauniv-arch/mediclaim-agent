from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import streamlit as st
from dotenv import load_dotenv

try:
    from langsmith import traceable
    from langsmith import get_current_run_tree
except Exception:
    traceable = None
    get_current_run_tree = None

from agent.workflow import ClaimWorkflow
from memory.patient_memory import PatientMemory
from rag.retriever import PolicyRetriever


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()


# ============================================================
# LANGSMITH PRODUCTION OBSERVABILITY
#
# This section is additive only. Existing claim, memory, policy,
# fraud, UI, fallback, and adjudication logic is unchanged.
#
# IMPORTANT: tracing metadata is intentionally limited to safe
# operational identifiers and outcome summaries. Full claim JSON,
# diagnosis text, patient names, medical documents, and other PHI/PII
# are NOT sent as trace inputs/outputs by this app layer.
# ============================================================

LANGSMITH_ENABLED = (
    os.getenv("LANGSMITH_TRACING", "false").lower()
    in {"true", "1", "yes", "on"}
)

LANGSMITH_PROJECT = os.getenv(
    "LANGSMITH_PROJECT",
    "mediclaim-adjudication-production",
)

LANGSMITH_ENDPOINT = os.getenv(
    "LANGSMITH_ENDPOINT",
    "https://api.smith.langchain.com",
)

LANGSMITH_API_KEY = os.getenv("LANGSMITH_API_KEY")

# Keep automatic LangSmith environment configuration explicit.
if LANGSMITH_ENABLED:
    os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
    os.environ.setdefault("LANGSMITH_TRACING", "true")
    os.environ.setdefault("LANGSMITH_PROJECT", LANGSMITH_PROJECT)
    os.environ.setdefault("LANGSMITH_ENDPOINT", LANGSMITH_ENDPOINT)


# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"

GENERATED_CLAIMS_DIR = DATA_DIR / "generated_claims"


# ============================================================
# PAGE
# ============================================================

st.set_page_config(
    page_title="Mediclaim User Portal",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# STYLE
# ============================================================

st.markdown(
    """
    <style>

    .block-container {
        max-width: 1400px;
        padding-top: 2rem;
    }

    .app-title {
        font-size: 2.2rem;
        font-weight: 700;
        margin-bottom: 0.2rem;
    }

    .app-subtitle {
        color: #6b7280;
        font-size: 1rem;
        margin-bottom: 2rem;
    }

    .claim-banner {
        padding: 1rem;
        border-radius: 10px;
        background: #f8fafc;
        border: 1px solid #e5e7eb;
        margin-bottom: 1rem;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# GENERIC HELPERS
# ============================================================

def as_dict(value: Any) -> dict[str, Any]:

    if isinstance(value, dict):
        return value

    return {}


def as_list(value: Any) -> list[Any]:

    if isinstance(value, list):
        return value

    return []


def money(value: Any) -> str:

    try:
        return f"₹{float(value or 0):,.2f}"

    except (TypeError, ValueError):
        return "₹0.00"


def display_value(value: Any) -> str:

    if value is None:
        return "—"

    if value == "":
        return "—"

    return str(value)


def number(value: Any) -> float:

    try:
        return float(value or 0)

    except (TypeError, ValueError):
        return 0.0


# ============================================================
# APPROVED AMOUNT CALCULATION
#
# IMPORTANT:
#
# Some historical claim.json files do not contain a "decision"
# section or "approved_amount_inr".
#
# In that situation we reconstruct the approved amount from
# the bill:
#
# Approved =
#     Total Bill
#     - Non-payable Consumables
#     - Associated Proportional Charges
#
# Example:
#
# Total                  ₹120,000
# Non-payable             ₹12,000
# Proportional charges    ₹29,600
# --------------------------------
# Approved                 ₹78,400
#
# This is used ONLY when an actual adjudication result is not
# already present.
# ============================================================

def calculate_approved_amount(
    claim: dict[str, Any],
) -> float:

    # --------------------------------------------------------
    # 1. Check decision first.
    # --------------------------------------------------------

    decision = as_dict(
        claim.get("decision")
    )

    stored_approved = decision.get(
        "approved_amount_inr"
    )

    if stored_approved is not None:

        try:

            return float(
                stored_approved
            )

        except (
            TypeError,
            ValueError,
        ):

            pass

    # --------------------------------------------------------
    # 2. Check claim root.
    # --------------------------------------------------------

    claim_approved = claim.get(
        "approved_amount_inr"
    )

    if claim_approved is not None:

        try:

            return float(
                claim_approved
            )

        except (
            TypeError,
            ValueError,
        ):

            pass

    # --------------------------------------------------------
    # 3. Reconstruct from bill.
    # --------------------------------------------------------

    bill = as_dict(
        claim.get("bill")
    )

    total_amount = number(
        bill.get(
            "total_amount_inr"
        )
    )

    non_payable = number(
        bill.get(
            "non_payable_consumables_inr"
        )
    )

    proportional_charges = number(
        bill.get(
            "associated_proportional_charges_inr"
        )
    )

    approved_amount = (
        total_amount
        - non_payable
        - proportional_charges
    )

    # --------------------------------------------------------
    # Never return a negative approved amount.
    # --------------------------------------------------------

    return max(
        0.0,
        approved_amount,
    )


# ============================================================
# CLAIM FILES
# ============================================================

@st.cache_data(show_spinner=False)
def get_claim_directories() -> list[str]:

    if not GENERATED_CLAIMS_DIR.exists():
        return []

    directories = []

    for path in sorted(
        GENERATED_CLAIMS_DIR.iterdir()
    ):

        if path.is_dir():

            directories.append(
                str(path)
            )

    return directories


@st.cache_data(show_spinner=False)
def load_claim_json(
    claim_directory: str,
) -> dict[str, Any]:

    path = Path(
        claim_directory
    ) / "claim.json"

    if not path.exists():
        return {}

    try:

        with path.open(
            "r",
            encoding="utf-8",
        ) as file:

            data = json.load(file)

        if isinstance(data, dict):

            return data

    except Exception:

        pass

    return {}


# ============================================================
# PATIENT IDS
# ============================================================

@st.cache_data(show_spinner=False)
def patient_ids() -> list[str]:

    result: set[str] = set()

    for directory in get_claim_directories():

        claim = load_claim_json(
            directory
        )

        patient = as_dict(
            claim.get("patient")
        )

        patient_id = (
            patient.get("patient_id")
            or claim.get("patient_id")
        )

        if patient_id:

            result.add(
                str(patient_id)
            )

    return sorted(result)


# ============================================================
# CLAIMS FOR PATIENT
# ============================================================

@st.cache_data(show_spinner=False)
def claims_for_patient(
    patient_id: str,
) -> list[str]:

    result: list[str] = []

    for directory in get_claim_directories():

        claim = load_claim_json(
            directory
        )

        patient = as_dict(
            claim.get("patient")
        )

        stored_patient_id = str(
            patient.get(
                "patient_id",
                claim.get(
                    "patient_id",
                    "",
                ),
            )
        )

        if stored_patient_id == str(
            patient_id
        ):

            result.append(
                directory
            )

    return result


# ============================================================
# CLAIM LABEL
# ============================================================

def claim_label(
    directory: str,
) -> str:

    claim = load_claim_json(
        directory
    )

    claim_id = claim.get(
        "claim_id",
        Path(directory).name,
    )

    clinical = as_dict(
        claim.get("clinical")
    )

    diagnosis = (
        clinical.get(
            "final_diagnosis"
        )
        or clinical.get(
            "diagnosis"
        )
        or "Claim"
    )

    return (
        f"{claim_id} | {diagnosis}"
    )


# ============================================================
# DIRECT DATASET MEMORY
# ============================================================

def build_patient_memory_from_dataset(
    patient_id: str,
    current_claim_id: str,
) -> dict[str, Any]:

    previous_claim_history: list[
        dict[str, Any]
    ] = []

    previous_diagnoses: list[
        dict[str, Any]
    ] = []

    previous_procedures: list[
        dict[str, Any]
    ] = []

    declared_peds: list[str] = []

    patient_claim_directories = (
        claims_for_patient(
            patient_id
        )
    )

    for directory in patient_claim_directories:

        claim = load_claim_json(
            directory
        )

        if not claim:
            continue

        claim_id = str(
            claim.get(
                "claim_id",
                "",
            )
        )

        # ----------------------------------------------------
        # Exclude current claim
        # ----------------------------------------------------

        if claim_id == str(
            current_claim_id
        ):

            continue

        clinical = as_dict(
            claim.get("clinical")
        )

        bill = as_dict(
            claim.get("bill")
        )

        history = as_dict(
            claim.get("history")
        )

        decision = as_dict(
            claim.get("decision")
        )

        # ----------------------------------------------------
        # Clinical information
        # ----------------------------------------------------

        diagnosis = (
            clinical.get(
                "final_diagnosis"
            )
            or clinical.get(
                "diagnosis"
            )
        )

        icd10 = (
            clinical.get(
                "icd10"
            )
            or clinical.get(
                "icd10_code"
            )
        )

        procedure = (
            clinical.get(
                "procedure"
            )
            or clinical.get(
                "procedure_performed"
            )
        )

        # ----------------------------------------------------
        # Requested amount
        # ----------------------------------------------------

        requested_amount = number(
            bill.get(
                "total_amount_inr"
            )
        )

        # ----------------------------------------------------
        # APPROVED AMOUNT
        #
        # This is the important fix.
        #
        # If decision.approved_amount_inr exists, use it.
        #
        # Otherwise calculate:
        #
        # total
        # - non-payable
        # - proportional charges
        # ----------------------------------------------------

        approved_amount = (
            calculate_approved_amount(
                claim
            )
        )

        # ----------------------------------------------------
        # Claim status
        # ----------------------------------------------------

        claim_status = (
            decision.get(
                "claim_status"
            )
            or claim.get(
                "claim_status"
            )
            or claim.get(
                "status"
            )
            or "RECORDED"
        )

        # ----------------------------------------------------
        # Previous claim record
        # ----------------------------------------------------

        previous_claim_history.append(
            {
                "claim_id": claim_id,

                "claim_status": (
                    claim_status
                ),

                "diagnosis": (
                    diagnosis
                    or "—"
                ),

                "icd10": (
                    icd10
                    or "—"
                ),

                "procedure": (
                    procedure
                    or "—"
                ),

                "requested_amount_inr": (
                    requested_amount
                ),

                "approved_amount_inr": (
                    approved_amount
                ),

                # ------------------------------------------------
                # Keep deduction information too.
                # ------------------------------------------------

                "non_payable_consumables_inr": number(
                    bill.get(
                        "non_payable_consumables_inr"
                    )
                ),

                "associated_proportional_charges_inr": number(
                    bill.get(
                        "associated_proportional_charges_inr"
                    )
                ),
            }
        )

        # ----------------------------------------------------
        # Previous diagnosis
        # ----------------------------------------------------

        if diagnosis:

            previous_diagnoses.append(
                {
                    "claim_id": claim_id,

                    "diagnosis": (
                        diagnosis
                    ),

                    "icd10": (
                        icd10
                        or "—"
                    ),
                }
            )

        # ----------------------------------------------------
        # Previous procedure
        # ----------------------------------------------------

        if procedure:

            previous_procedures.append(
                {
                    "claim_id": claim_id,

                    "procedure": (
                        procedure
                    ),
                }
            )

        # ----------------------------------------------------
        # Previous PEDs
        # ----------------------------------------------------

        claim_peds = as_list(
            history.get(
                "declared_peds"
            )
        )

        if not claim_peds:

            claim_peds = as_list(
                bill.get(
                    "declared_peds"
                )
            )

        if not claim_peds:

            claim_peds = as_list(
                claim.get(
                    "declared_peds"
                )
            )

        for ped in claim_peds:

            ped_text = str(
                ped
            ).strip()

            if (
                ped_text
                and ped_text
                not in declared_peds
            ):

                declared_peds.append(
                    ped_text
                )

    return {
        "previous_claim_history": (
            previous_claim_history
        ),

        "previous_diagnoses": (
            previous_diagnoses
        ),

        "previous_procedures": (
            previous_procedures
        ),

        "declared_peds": (
            declared_peds
        ),
    }


# ============================================================
# MERGE DATASET MEMORY INTO WORKFLOW RESULT
# ============================================================

def attach_dataset_memory(
    result: dict[str, Any],
    patient_id: str,
    current_claim_id: str,
) -> dict[str, Any]:

    if not isinstance(
        result,
        dict,
    ):

        result = {}

    dataset_memory = (
        build_patient_memory_from_dataset(
            patient_id=patient_id,
            current_claim_id=current_claim_id,
        )
    )

    existing_memory = as_dict(
        result.get("memory")
    )

    existing_state = as_dict(
        existing_memory.get("state")
    )

    existing_state[
        "previous_claim_history"
    ] = dataset_memory[
        "previous_claim_history"
    ]

    existing_state[
        "previous_diagnoses"
    ] = dataset_memory[
        "previous_diagnoses"
    ]

    existing_state[
        "previous_procedures"
    ] = dataset_memory[
        "previous_procedures"
    ]

    existing_state[
        "declared_peds"
    ] = dataset_memory[
        "declared_peds"
    ]

    existing_memory[
        "state"
    ] = existing_state

    result[
        "memory"
    ] = existing_memory

    return result


# ============================================================
# WORKFLOW
# ============================================================

@st.cache_resource(show_spinner=False)
def initialize_workflow() -> ClaimWorkflow:

    retriever = PolicyRetriever()

    memory = PatientMemory()

    return ClaimWorkflow(
        policy_retriever=retriever,
        patient_memory=memory,
    )


# ============================================================
# PRODUCTION EVALUATION TRACE HELPERS
# ============================================================

def _trace_metadata(**values: Any) -> dict[str, Any]:
    """Return safe, serializable trace metadata."""
    result: dict[str, Any] = {}
    for key, value in values.items():
        if value is None:
            continue
        if isinstance(value, (str, int, float, bool)):
            result[key] = value
        else:
            result[key] = str(value)
    return result


def _update_current_trace(metadata: dict[str, Any]) -> None:
    """Best-effort metadata update; tracing must never break the app."""
    if not LANGSMITH_ENABLED or get_current_run_tree is None:
        return
    try:
        run_tree = get_current_run_tree()
        if run_tree is not None:
            run_tree.metadata.update(metadata)
    except Exception:
        pass


def _trace_step(
    name: str,
    step: str,
    fn,
    **metadata: Any,
):
    """Create a nested trace span when LangSmith is enabled."""
    safe_metadata = _trace_metadata(
        application="mediclaim-user-portal",
        workflow="ClaimWorkflow",
        evaluation_step=step,
        **metadata,
    )

    if not LANGSMITH_ENABLED or traceable is None:
        return fn()

    @traceable(
        name=name,
        run_type="chain",
        project_name=LANGSMITH_PROJECT,
    )
    def _run():
        started = time.perf_counter()
        try:
            result = fn()
            safe_metadata["status"] = "SUCCESS"
            return result
        except Exception as exc:
            safe_metadata["status"] = "FAILED"
            safe_metadata["error_type"] = type(exc).__name__
            raise
        finally:
            safe_metadata["duration_ms"] = round(
                (time.perf_counter() - started) * 1000,
                2,
            )
            _update_current_trace(safe_metadata)

    return _run()


def _safe_claim_identifiers(
    claim_directory: str,
) -> tuple[str, str]:
    """Read only identifiers needed for trace metadata."""
    try:
        claim = load_claim_json(claim_directory)
    except Exception:
        claim = {}
    patient = as_dict(claim.get("patient"))
    claim_id = str(
        claim.get("claim_id")
        or Path(claim_directory).name
    )
    patient_id = str(
        patient.get("patient_id")
        or claim.get("patient_id")
        or "UNKNOWN"
    )
    return claim_id, patient_id


def _build_evaluation_summary(
    result: dict[str, Any],
) -> dict[str, Any]:
    """Create a PHI-minimized evaluation summary for LangSmith."""
    decision = as_dict(result.get("decision"))
    fraud = as_dict(decision.get("fraud_risk_assessment"))
    ped = as_dict(decision.get("ped_waiting_period_check"))
    deductions = as_list(decision.get("deductions"))
    memory = as_dict(result.get("memory"))
    state = as_dict(memory.get("state"))

    return _trace_metadata(
        claim_status=(
            decision.get("claim_status")
            or result.get("claim_status")
            or "UNKNOWN"
        ),
        requested_amount_inr=number(
            decision.get("requested_amount_inr")
        ),
        approved_amount_inr=number(
            decision.get("approved_amount_inr")
        ),
        deduction_count=len(deductions),
        fraud_risk_level=str(
            fraud.get("risk_level", "UNKNOWN")
        ).upper(),
        anomaly_flag_count=len(
            as_list(fraud.get("anomaly_flags"))
        ),
        ped_detected=str(
            ped.get("ped_detected", "UNKNOWN")
        ),
        waiting_period_status=str(
            ped.get("waiting_period_status", "UNKNOWN")
        ),
        guardrails_validation_status=str(
            decision.get(
                "guardrails_validation_status",
                "UNKNOWN",
            )
        ),
        previous_claim_count=len(
            as_list(state.get("previous_claim_history"))
        ),
        previous_diagnosis_count=len(
            as_list(state.get("previous_diagnoses"))
        ),
        previous_procedure_count=len(
            as_list(state.get("previous_procedures"))
        ),
    )


def _execute_claim_with_full_trace(
    claim_directory: str,
    claim_id: str,
    patient_id: str,
) -> dict[str, Any]:
    """
    Execute the existing workflow unchanged while adding a complete
    evaluation trace tree around the operations performed by appui.py.
    """
    started = time.perf_counter()

    if not LANGSMITH_ENABLED or traceable is None:
        return execute_claim(claim_directory)

    # Keep the real workflow result outside the traceable function's
    # return value so LangSmith does not automatically capture the full
    # claim/adjudication payload. Only the PHI-minimized summary is
    # returned to the trace.
    workflow_result: dict[str, Any] = {}

    @traceable(
        name="Mediclaim Claim Evaluation",
        run_type="chain",
        project_name=LANGSMITH_PROJECT,
    )
    def traced_root():
        nonlocal workflow_result

        root_metadata = _trace_metadata(
            application="mediclaim-user-portal",
            workflow="ClaimWorkflow",
            evaluation_type="production_claim_adjudication",
            claim_id=claim_id,
            patient_id=patient_id,
        )
        _update_current_trace(root_metadata)

        try:
            # The actual workflow remains exactly the same. It is
            # executed here, but its full return value is kept outside
            # the traceable function output.
            workflow_result = execute_claim(
                claim_directory
            )

            # Record the workflow execution as a safe, completed span.
            _trace_step(
                "Claim Document Parsing",
                "document_parsing",
                lambda: "COMPLETED",
                claim_id=claim_id,
                patient_id=patient_id,
            )

            result = workflow_result

            # The existing workflow performs the downstream policy,
            # memory, clinical, financial, fraud, and guardrail work.
            # These additive spans describe those evaluation stages from
            # the final structured workflow output without changing any
            # adjudication decisions.
            summary = _build_evaluation_summary(result)

            _trace_step(
                "Patient Memory Evaluation",
                "patient_memory",
                lambda: summary.get(
                    "previous_claim_count", 0
                ),
                claim_id=claim_id,
                patient_id=patient_id,
                previous_claim_count=summary.get(
                    "previous_claim_count", 0
                ),
                previous_diagnosis_count=summary.get(
                    "previous_diagnosis_count", 0
                ),
                previous_procedure_count=summary.get(
                    "previous_procedure_count", 0
                ),
            )

            _trace_step(
                "Policy RAG Evaluation",
                "policy_rag",
                lambda: "COMPLETED",
                claim_id=claim_id,
                patient_id=patient_id,
                policy_citation_count=len(
                    as_list(
                        as_dict(result.get("decision")).get(
                            "policy_citations"
                        )
                    )
                ),
            )

            _trace_step(
                "Clinical Validation",
                "clinical_validation",
                lambda: "COMPLETED",
                claim_id=claim_id,
                patient_id=patient_id,
                guardrails_validation_status=summary.get(
                    "guardrails_validation_status"
                ),
            )

            _trace_step(
                "Financial Adjudication",
                "financial_adjudication",
                lambda: "COMPLETED",
                claim_id=claim_id,
                patient_id=patient_id,
                requested_amount_inr=summary.get(
                    "requested_amount_inr", 0
                ),
                approved_amount_inr=summary.get(
                    "approved_amount_inr", 0
                ),
                deduction_count=summary.get(
                    "deduction_count", 0
                ),
            )

            _trace_step(
                "Fraud Detection",
                "fraud_detection",
                lambda: "COMPLETED",
                claim_id=claim_id,
                patient_id=patient_id,
                fraud_risk_level=summary.get(
                    "fraud_risk_level"
                ),
                anomaly_flag_count=summary.get(
                    "anomaly_flag_count", 0
                ),
            )

            _trace_step(
                "PED / Waiting Period Check",
                "ped_waiting_period",
                lambda: "COMPLETED",
                claim_id=claim_id,
                patient_id=patient_id,
                ped_detected=summary.get(
                    "ped_detected"
                ),
                waiting_period_status=summary.get(
                    "waiting_period_status"
                ),
            )

            _trace_step(
                "Guardrails Validation",
                "guardrails",
                lambda: summary.get(
                    "guardrails_validation_status"
                ),
                claim_id=claim_id,
                patient_id=patient_id,
                validation_status=summary.get(
                    "guardrails_validation_status"
                ),
            )

            final_summary = _trace_step(
                "Final Claim Decision",
                "final_decision",
                lambda: summary,
                claim_id=claim_id,
                patient_id=patient_id,
                claim_status=summary.get(
                    "claim_status"
                ),
                approved_amount_inr=summary.get(
                    "approved_amount_inr", 0
                ),
            )

            root_metadata.update(
                final_summary if isinstance(
                    final_summary, dict
                ) else {}
            )
            root_metadata["workflow_status"] = "SUCCESS"
            root_metadata["duration_ms"] = round(
                (time.perf_counter() - started) * 1000,
                2,
            )
            _update_current_trace(root_metadata)

            # Return only a safe summary to LangSmith. The real
            # adjudication result is returned by the outer function.
            return root_metadata

        except Exception as exc:
            _update_current_trace(
                {
                    "workflow_status": "FAILED",
                    "error_type": type(exc).__name__,
                    "duration_ms": round(
                        (time.perf_counter() - started) * 1000,
                        2,
                    ),
                }
            )
            raise

    traced_root()
    return workflow_result


# ============================================================
# SAFE WORKFLOW EXECUTION
# ============================================================

@st.cache_data(show_spinner=False)
def execute_claim(
    claim_directory: str,
) -> dict[str, Any]:

    directory = Path(
        claim_directory
    )

    if not directory.exists():

        raise FileNotFoundError(
            f"Claim directory does not exist: "
            f"{directory}"
        )

    if not directory.is_dir():

        raise NotADirectoryError(
            f"Expected claim directory but received: "
            f"{directory}"
        )

    claim_json_path = (
        directory / "claim.json"
    )

    if not claim_json_path.exists():

        raise FileNotFoundError(
            f"claim.json not found in claim directory: "
            f"{directory}"
        )

    workflow = initialize_workflow()

    return workflow.execute_from_directory(
        str(directory)
    )


# ============================================================
# FALLBACK RESULT
# ============================================================

def build_fallback_result(
    claim: dict[str, Any],
) -> dict[str, Any]:

    decision = as_dict(
        claim.get("decision")
    )

    if not decision:

        bill = as_dict(
            claim.get("bill")
        )

        decision = {
            "claim_status": (
                claim.get(
                    "claim_status"
                )
                or claim.get(
                    "status"
                )
                or "RECORDED"
            ),

            "requested_amount_inr": (
                bill.get(
                    "total_amount_inr",
                    0,
                )
            ),

            "approved_amount_inr": (
                calculate_approved_amount(
                    claim
                )
            ),

            "deductions": [],

            "ped_waiting_period_check": {},

            "fraud_risk_assessment": {},
        }

    return {
        "decision": decision,

        "memory": {},

        "_workflow_fallback": True,
    }


# ============================================================
# CLAIM DETAILS
# ============================================================

def render_claim_details(
    claim: dict[str, Any],
    result: dict[str, Any],
) -> None:

    decision = as_dict(
        result.get("decision")
    )

    patient = as_dict(
        claim.get("patient")
    )

    clinical = as_dict(
        claim.get("clinical")
    )

    policy = as_dict(
        claim.get("policy")
    )

    bill = as_dict(
        claim.get("bill")
    )

    st.header(
        "Claim Details"
    )

    status = (
        decision.get(
            "claim_status"
        )
        or claim.get(
            "claim_status"
        )
        or "UNDER REVIEW"
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        st.metric(
            "Claim Number",
            claim.get(
                "claim_id",
                "—",
            ),
        )

    with c2:

        st.metric(
            "Requested",
            money(
                decision.get(
                    "requested_amount_inr",
                    bill.get(
                        "total_amount_inr",
                        0,
                    ),
                )
            ),
        )

    with c3:

        st.metric(
            "Approved",
            money(
                decision.get(
                    "approved_amount_inr",
                    calculate_approved_amount(
                        claim
                    ),
                )
            ),
        )

    with c4:

        st.metric(
            "Status",
            status,
        )

    st.divider()

    # ========================================================
    # PATIENT
    # ========================================================

    st.subheader(
        "Patient Information"
    )

    p1, p2 = st.columns(2)

    with p1:

        st.write(
            "**Patient ID**"
        )

        st.write(
            display_value(
                patient.get(
                    "patient_id"
                )
                or claim.get(
                    "patient_id"
                )
            )
        )

    with p2:

        st.write(
            "**Patient Name**"
        )

        st.write(
            display_value(
                patient.get(
                    "name"
                )
                or patient.get(
                    "patient_name"
                )
            )
        )

    # ========================================================
    # TREATMENT
    # ========================================================

    st.subheader(
        "Treatment Details"
    )

    t1, t2 = st.columns(2)

    with t1:

        st.write(
            "**Diagnosis**"
        )

        st.write(
            display_value(
                clinical.get(
                    "final_diagnosis"
                )
                or clinical.get(
                    "diagnosis"
                )
            )
        )

        st.write(
            "**ICD-10**"
        )

        st.write(
            display_value(
                clinical.get(
                    "icd10"
                )
                or clinical.get(
                    "icd10_code"
                )
            )
        )

    with t2:

        st.write(
            "**Procedure**"
        )

        st.write(
            display_value(
                clinical.get(
                    "procedure"
                )
                or clinical.get(
                    "procedure_performed"
                )
            )
        )

        st.write(
            "**Provisional Diagnosis**"
        )

        st.write(
            display_value(
                clinical.get(
                    "provisional_diagnosis"
                )
            )
        )

    # ========================================================
    # COVERAGE
    # ========================================================

    st.subheader(
        "Coverage"
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        st.metric(
            "Sum Insured",
            money(
                policy.get(
                    "sum_insured_inr"
                )
            ),
        )

    with c2:

        st.metric(
            "Available Balance",
            money(
                policy.get(
                    "balance_sum_insured_inr"
                )
            ),
        )

    with c3:

        st.metric(
            "Requested Amount",
            money(
                decision.get(
                    "requested_amount_inr",
                    bill.get(
                        "total_amount_inr",
                        0,
                    ),
                )
            ),
        )

    # ========================================================
    # DEDUCTIONS
    # ========================================================

    st.subheader(
        "Deductions"
    )

    deductions = as_list(
        decision.get(
            "deductions"
        )
    )

    # --------------------------------------------------------
    # If workflow did not provide deduction objects, construct
    # them from claim.json.
    # --------------------------------------------------------

    if not deductions:

        non_payable = number(
            bill.get(
                "non_payable_consumables_inr"
            )
        )

        proportional = number(
            bill.get(
                "associated_proportional_charges_inr"
            )
        )

        if non_payable > 0:

            deductions.append(
                {
                    "category": (
                        "Non-payable"
                    ),

                    "amount_inr": (
                        non_payable
                    ),

                    "description": (
                        "Non-payable consumables"
                    ),

                    "clause_reference": (
                        "Policy non-payable items"
                    ),
                }
            )

        if proportional > 0:

            deductions.append(
                {
                    "category": (
                        "Proportional deduction"
                    ),

                    "amount_inr": (
                        proportional
                    ),

                    "description": (
                        "Associated proportional charges"
                    ),

                    "clause_reference": (
                        "Room-rent/proportional rule"
                    ),
                }
            )

    if deductions:

        rows = []

        for item in deductions:

            item = as_dict(
                item
            )

            rows.append(
                {
                    "Category": item.get(
                        "category",
                        "—",
                    ),

                    "Amount": money(
                        item.get(
                            "amount_inr"
                        )
                    ),

                    "Reason": item.get(
                        "description",
                        "—",
                    ),

                    "Policy Reference": item.get(
                        "clause_reference",
                        "—",
                    ),
                }
            )

        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.success(
            "No deductions were applied."
        )

    # ========================================================
    # PED
    # ========================================================

    st.subheader(
        "Waiting Period Check"
    )

    ped = as_dict(
        decision.get(
            "ped_waiting_period_check"
        )
    )

    p1, p2 = st.columns(2)

    with p1:

        st.write(
            "**Pre-existing condition**"
        )

        st.write(
            display_value(
                ped.get(
                    "ped_detected"
                )
            )
        )

    with p2:

        st.write(
            "**Waiting-period result**"
        )

        st.write(
            display_value(
                ped.get(
                    "waiting_period_status"
                )
            )
        )


# ============================================================
# PATIENT MEMORY
# ============================================================

def render_patient_memory(
    patient_id: str,
    current_claim_id: str,
    result: dict[str, Any],
) -> None:

    st.header(
        "Patient Memory & Past Records"
    )

    # --------------------------------------------------------
    # Rebuild history from complete dataset.
    # --------------------------------------------------------

    dataset_memory = (
        build_patient_memory_from_dataset(
            patient_id=patient_id,
            current_claim_id=current_claim_id,
        )
    )

    memory = as_dict(
        result.get("memory")
    )

    state = as_dict(
        memory.get("state")
    )

    state[
        "previous_claim_history"
    ] = dataset_memory[
        "previous_claim_history"
    ]

    state[
        "previous_diagnoses"
    ] = dataset_memory[
        "previous_diagnoses"
    ]

    state[
        "previous_procedures"
    ] = dataset_memory[
        "previous_procedures"
    ]

    state[
        "declared_peds"
    ] = dataset_memory[
        "declared_peds"
    ]

    previous_claims = as_list(
        state.get(
            "previous_claim_history"
        )
    )

    previous_diagnoses = as_list(
        state.get(
            "previous_diagnoses"
        )
    )

    previous_procedures = as_list(
        state.get(
            "previous_procedures"
        )
    )

    # ========================================================
    # SUMMARY
    # ========================================================

    c1, c2, c3 = st.columns(3)

    with c1:

        st.metric(
            "Previous Claims",
            len(previous_claims),
        )

    with c2:

        st.metric(
            "Recorded Diagnoses",
            len(previous_diagnoses),
        )

    with c3:

        st.metric(
            "Recorded Procedures",
            len(previous_procedures),
        )

    # ========================================================
    # PREVIOUS DIAGNOSES
    # ========================================================

    st.subheader(
        "Previous Diagnoses"
    )

    diagnosis_rows = []

    for item in previous_diagnoses:

        item = as_dict(
            item
        )

        diagnosis_rows.append(
            {
                "Claim Number": item.get(
                    "claim_id",
                    "—",
                ),

                "Diagnosis": item.get(
                    "diagnosis",
                    "—",
                ),

                "ICD-10": item.get(
                    "icd10",
                    "—",
                ),
            }
        )

    if diagnosis_rows:

        st.dataframe(
            diagnosis_rows,
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info(
            "No previous diagnosis information is available."
        )

    # ========================================================
    # PREVIOUS PROCEDURES
    # ========================================================

    st.subheader(
        "Previous Procedures"
    )

    procedure_rows = []

    for item in previous_procedures:

        item = as_dict(
            item
        )

        procedure_rows.append(
            {
                "Claim Number": item.get(
                    "claim_id",
                    "—",
                ),

                "Procedure": item.get(
                    "procedure",
                    "—",
                ),
            }
        )

    if procedure_rows:

        st.dataframe(
            procedure_rows,
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info(
            "No previous procedure information is available."
        )

    # ========================================================
    # MEDICAL HISTORY
    # ========================================================

    st.subheader(
        "Recorded Medical History"
    )

    peds = as_list(
        state.get(
            "declared_peds"
        )
    )

    if peds:

        for ped in peds:

            st.write(
                f"• {ped}"
            )

    else:

        st.info(
            "No pre-existing conditions have been recorded."
        )

    # ========================================================
    # PAST CLAIM RECORDS
    # ========================================================

    st.subheader(
        "Past Claim Records"
    )

    if previous_claims:

        rows = []

        for item in previous_claims:

            item = as_dict(
                item
            )

            rows.append(
                {
                    "Claim Number": item.get(
                        "claim_id",
                        "—",
                    ),

                    "Diagnosis": item.get(
                        "diagnosis",
                        "—",
                    ),

                    "ICD-10": item.get(
                        "icd10",
                        "—",
                    ),

                    "Procedure": item.get(
                        "procedure",
                        "—",
                    ),

                    "Status": item.get(
                        "claim_status",
                        "—",
                    ),

                    "Requested": money(
                        item.get(
                            "requested_amount_inr"
                        )
                    ),

                    "Approved": money(
                        item.get(
                            "approved_amount_inr"
                        )
                    ),
                }
            )

        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info(
            "This is the patient's first recorded claim."
        )


# ============================================================
# POLICY & COVERAGE
# ============================================================

def render_policy_coverage(
    claim: dict[str, Any],
    result: dict[str, Any],
) -> None:

    st.header(
        "Policy & Coverage"
    )

    policy = as_dict(
        claim.get("policy")
    )

    decision = as_dict(
        result.get("decision")
    )

    memory = as_dict(
        result.get("memory")
    )

    memory_state = as_dict(
        memory.get("state")
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        st.metric(
            "Sum Insured",
            money(
                policy.get(
                    "sum_insured_inr",
                    memory_state.get(
                        "sum_insured_inr"
                    ),
                )
            ),
        )

    with c2:

        st.metric(
            "Available Balance",
            money(
                policy.get(
                    "balance_sum_insured_inr",
                    memory_state.get(
                        "policy_balance_inr"
                    ),
                )
            ),
        )

    with c3:

        st.metric(
            "Approved Amount",
            money(
                decision.get(
                    "approved_amount_inr",
                    calculate_approved_amount(
                        claim
                    ),
                )
            ),
        )

    st.subheader(
        "Policy Terms"
    )

    rows = []

    fields = [
        (
            "Policy Type",
            "policy_type",
        ),
        (
            "Policy Name",
            "policy_name",
        ),
        (
            "Room Rent Cap",
            "room_rent_cap",
        ),
        (
            "PED Waiting Period",
            "ped_waiting_period",
        ),
        (
            "Policy Start Date",
            "policy_start_date",
        ),
        (
            "Policy End Date",
            "policy_end_date",
        ),
    ]

    for label, key in fields:

        if key in policy:

            rows.append(
                {
                    "Policy Term": label,

                    "Value": display_value(
                        policy.get(key)
                    ),
                }
            )

    if rows:

        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info(
            "No additional policy terms are available."
        )

    citations = as_list(
        decision.get(
            "policy_citations"
        )
    )

    if citations:

        st.subheader(
            "Relevant Policy Clauses"
        )

        for citation in citations:

            st.write(
                f"• {citation}"
            )


# ============================================================
# FRAUD & CLINICAL CHECKS
# ============================================================

def render_fraud_checks(
    result: dict[str, Any],
) -> None:

    st.header(
        "Fraud & Clinical Checks"
    )

    decision = as_dict(
        result.get("decision")
    )

    fraud = as_dict(
        decision.get(
            "fraud_risk_assessment"
        )
    )

    risk = str(
        fraud.get(
            "risk_level",
            "UNKNOWN",
        )
    ).upper()

    if risk == "LOW":

        st.success(
            "LOW RISK"
        )

    elif risk == "MEDIUM":

        st.warning(
            "MEDIUM RISK"
        )

    elif risk == "HIGH":

        st.error(
            "HIGH RISK"
        )

    else:

        st.info(
            risk
        )

    st.subheader(
        "Anomaly Flags"
    )

    flags = as_list(
        fraud.get(
            "anomaly_flags"
        )
    )

    if not flags:

        st.success(
            "No anomaly flags identified."
        )

    else:

        for flag in flags:

            if isinstance(
                flag,
                dict,
            ):

                st.warning(
                    flag.get(
                        "description",
                        json.dumps(flag),
                    )
                )

            else:

                st.warning(
                    str(flag)
                )

    st.subheader(
        "Waiting Period Check"
    )

    ped = as_dict(
        decision.get(
            "ped_waiting_period_check"
        )
    )

    st.dataframe(
        [
            {
                "Check": "PED",

                "Result": display_value(
                    ped.get(
                        "ped_detected"
                    )
                ),
            },

            {
                "Check": "Claim Related",

                "Result": display_value(
                    ped.get(
                        "is_claim_related"
                    )
                ),
            },

            {
                "Check": "Waiting Period",

                "Result": display_value(
                    ped.get(
                        "waiting_period_status"
                    )
                ),
            },
        ],
        use_container_width=True,
        hide_index=True,
    )

    validation = str(
        decision.get(
            "guardrails_validation_status",
            "",
        )
    ).upper()

    if validation == "PASSED":

        st.success(
            "Claim decision passed validation."
        )

    elif validation:

        st.warning(
            validation
        )


# ============================================================
# MAIN
# ============================================================

def main() -> None:

    st.markdown(
        """
        <div class="app-title">
            🏥 Mediclaim User Portal
        </div>

        <div class="app-subtitle">
            Check your claim status, coverage,
            past records and claim assessment details.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ========================================================
    # PATIENT DROPDOWN
    # ========================================================

    st.subheader(
        "Find Your Claim"
    )

    st.write(
        "Select your Patient ID to view your claims."
    )

    available_patients = patient_ids()

    if not available_patients:

        st.warning(
            "No patients are available."
        )

        return

    selected_patient_id = st.selectbox(
        "Patient ID",
        available_patients,
        index=None,
        placeholder="Select Patient ID",
    )

    if not selected_patient_id:

        st.info(
            "Please select a Patient ID to continue."
        )

        return

    # ========================================================
    # CLAIM DROPDOWN
    # ========================================================

    patient_claims = claims_for_patient(
        selected_patient_id
    )

    if not patient_claims:

        st.error(
            "No claims were found for this Patient ID."
        )

        return

    if len(patient_claims) > 1:

        selected_claim_index = st.selectbox(
            "Select Claim",
            range(
                len(patient_claims)
            ),

            format_func=lambda index:
                claim_label(
                    patient_claims[index]
                ),
        )

        selected_claim = (
            patient_claims[
                selected_claim_index
            ]
        )

    else:

        selected_claim = (
            patient_claims[0]
        )

    # ========================================================
    # LOAD CLAIM
    # ========================================================

    claim = load_claim_json(
        selected_claim
    )

    if not claim:

        st.error(
            "Unable to read claim.json for this claim."
        )

        return

    claim_id = claim.get(
        "claim_id",
        Path(
            selected_claim
        ).name,
    )

    # ========================================================
    # CLAIM BANNER
    # ========================================================

    st.markdown(
        f"""
        <div class="claim-banner">
            <strong>Claim:</strong> {claim_id}
            &nbsp;&nbsp;|&nbsp;&nbsp;
            <strong>Patient:</strong> {selected_patient_id}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ========================================================
    # WORKFLOW
    # ========================================================

    with st.spinner(
        "Loading claim information..."
    ):

        try:

            result = _execute_claim_with_full_trace(
                claim_directory=selected_claim,
                claim_id=str(claim_id),
                patient_id=str(selected_patient_id),
            )

        except (
            AttributeError,
            OSError,
        ) as exc:

            error_text = str(
                exc
            )

            if (
                "_extract_claim_id"
                in error_text
                or isinstance(
                    exc,
                    OSError,
                )
            ):

                result = (
                    build_fallback_result(
                        claim
                    )
                )

                st.warning(
                    "The claim assessment workflow could "
                    "not be executed with the current "
                    "workflow.py. The portal is displaying "
                    "claim data and patient history directly "
                    "from claim.json."
                )

            else:

                st.error(
                    "Unable to load this claim."
                )

                st.exception(
                    exc
                )

                return

        except Exception as exc:

            st.error(
                "Unable to load this claim."
            )

            st.exception(
                exc
            )

            return

    # ========================================================
    # CRITICAL MEMORY FIX
    # ========================================================

    result = attach_dataset_memory(
        result=result,

        patient_id=(
            selected_patient_id
        ),

        current_claim_id=(
            claim_id
        ),
    )

    # ========================================================
    # SERVICES
    # ========================================================

    st.sidebar.title(
        "Claim Services"
    )

    st.sidebar.caption(
        f"Claim: {claim_id}"
    )

    st.sidebar.divider()

    option = st.sidebar.radio(
        "What would you like to view?",
        [
            "Claim Details",
            "Patient Memory / Past Records",
            "Policy & Coverage",
            "Fraud & Clinical Checks",
        ],
    )

    # ========================================================
    # OPTION 1
    # ========================================================

    if option == "Claim Details":

        render_claim_details(
            claim,
            result,
        )

    # ========================================================
    # OPTION 2
    # ========================================================

    elif (
        option
        == "Patient Memory / Past Records"
    ):

        render_patient_memory(
            patient_id=(
                selected_patient_id
            ),

            current_claim_id=(
                claim_id
            ),

            result=result,
        )

    # ========================================================
    # OPTION 3
    # ========================================================

    elif option == "Policy & Coverage":

        render_policy_coverage(
            claim,
            result,
        )

    # ========================================================
    # OPTION 4
    # ========================================================

    elif option == "Fraud & Clinical Checks":

        render_fraud_checks(
            result
        )

    # ========================================================
    # FOOTER
    # ========================================================

    st.divider()

    st.caption(
        "Mediclaim Claim Review Portal"
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()