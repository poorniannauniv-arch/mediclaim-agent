from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import streamlit as st
from dotenv import load_dotenv

from agent.workflow import ClaimWorkflow
from memory.patient_memory import PatientMemory
from rag.retriever import PolicyRetriever


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()


# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"

GENERATED_CLAIMS_DIR = (
    DATA_DIR / "generated_claims"
)


# ============================================================
# STREAMLIT PAGE
# ============================================================

st.set_page_config(
    page_title="Mediclaim User Portal",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# UI STYLE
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

    .section-title {
        font-size: 1.25rem;
        font-weight: 650;
        margin-top: 1rem;
        margin-bottom: 0.8rem;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# WORKFLOW INITIALIZATION
# ============================================================

@st.cache_resource(show_spinner=False)
def initialize_workflow() -> ClaimWorkflow:
    """
    Initialize the existing adjudication workflow.

    The underlying architecture remains unchanged:

        PolicyRetriever
                |
                v
        PatientMemory
                |
                v
        ClaimWorkflow
    """

    retriever = PolicyRetriever()

    patient_memory = PatientMemory()

    workflow = ClaimWorkflow(
        policy_retriever=retriever,
        patient_memory=patient_memory,
    )

    return workflow


# ============================================================
# GENERAL HELPERS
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

    except (
        TypeError,
        ValueError,
    ):
        return "₹0.00"


def display_value(value: Any) -> str:
    if value is None:
        return "—"

    if value == "":
        return "—"

    return str(value)


# ============================================================
# CLAIM DATA
# ============================================================

def get_claim_directories() -> list[Path]:

    if not GENERATED_CLAIMS_DIR.exists():
        return []

    return sorted(
        [
            directory
            for directory in GENERATED_CLAIMS_DIR.iterdir()
            if directory.is_dir()
        ],
        key=lambda x: x.name,
    )


def load_claim_json(
    claim_dir: Path,
) -> dict[str, Any]:

    claim_file = (
        claim_dir / "claim.json"
    )

    if not claim_file.exists():
        return {}

    try:

        with claim_file.open(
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
# PATIENT ID DISCOVERY
# ============================================================

def get_patient_ids() -> list[str]:

    patient_ids = set()

    for claim_dir in get_claim_directories():

        claim_data = load_claim_json(
            claim_dir
        )

        patient = as_dict(
            claim_data.get("patient")
        )

        patient_id = patient.get(
            "patient_id"
        )

        if patient_id:

            patient_ids.add(
                str(patient_id)
            )

    return sorted(
        patient_ids
    )


# ============================================================
# CLAIM SEARCH FOR PATIENT
# ============================================================

def get_claims_for_patient(
    patient_id: str,
) -> list[Path]:

    matching_claims = []

    for claim_dir in get_claim_directories():

        claim_data = load_claim_json(
            claim_dir
        )

        patient = as_dict(
            claim_data.get("patient")
        )

        stored_patient_id = str(
            patient.get(
                "patient_id",
                "",
            )
        )

        if stored_patient_id == str(
            patient_id
        ):

            matching_claims.append(
                claim_dir
            )

    return matching_claims


# ============================================================
# CLAIM DISPLAY NAME
# ============================================================

def claim_display_name(
    claim_dir: Path,
) -> str:

    claim_data = load_claim_json(
        claim_dir
    )

    claim_id = claim_data.get(
        "claim_id",
        claim_dir.name,
    )

    patient = as_dict(
        claim_data.get("patient")
    )

    patient_id = patient.get(
        "patient_id",
        "Patient",
    )

    clinical = as_dict(
        claim_data.get("clinical")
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
        f"{claim_id}  |  "
        f"{patient_id}  |  "
        f"{diagnosis}"
    )


# ============================================================
# EXECUTE CLAIM
# ============================================================

@st.cache_data(
    show_spinner=False
)
def execute_claim(
    claim_directory: str,
) -> dict[str, Any]:

    workflow = (
        initialize_workflow()
    )

    return (
        workflow.execute_from_directory(
            claim_directory
        )
    )


# ============================================================
# RESULT HELPERS
# ============================================================

def get_decision(
    result: dict[str, Any],
) -> dict[str, Any]:

    return as_dict(
        result.get("decision")
    )


def get_memory(
    result: dict[str, Any],
) -> dict[str, Any]:

    memory = as_dict(
        result.get("memory")
    )

    return as_dict(
        memory.get("state")
    )


# ============================================================
# OPTION 1
# CLAIM DETAILS
# ============================================================

def render_claim_details(
    claim_data: dict[str, Any],
    result: dict[str, Any],
) -> None:

    decision = get_decision(
        result
    )

    st.header(
        "Claim Details"
    )

    patient = as_dict(
        claim_data.get("patient")
    )

    clinical = as_dict(
        claim_data.get("clinical")
    )

    policy = as_dict(
        claim_data.get("policy")
    )

    bill = as_dict(
        claim_data.get("bill")
    )

    # --------------------------------------------------------
    # Claim ID
    # --------------------------------------------------------

    claim_id = (
        decision.get(
            "claim_id"
        )
        or claim_data.get(
            "claim_id"
        )
        or "—"
    )

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    col1, col2, col3, col4 = (
        st.columns(4)
    )

    with col1:

        st.metric(
            "Claim Number",
            claim_id,
        )

    with col2:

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

    with col3:

        st.metric(
            "Approved",
            money(
                decision.get(
                    "approved_amount_inr",
                    0,
                )
            ),
        )

    with col4:

        st.metric(
            "Claim Status",
            display_value(
                decision.get(
                    "claim_status"
                )
            ),
        )

    st.divider()

    # --------------------------------------------------------
    # Status
    # --------------------------------------------------------

    status = str(
        decision.get(
            "claim_status",
            "",
        )
    ).upper()

    if status == "APPROVED":

        st.success(
            "Your claim has been approved."
        )

    elif status == "PARTIAL_APPROVAL":

        st.warning(
            "Your claim has been partially approved."
        )

    elif status == "REJECTED":

        st.error(
            "Your claim has been rejected."
        )

    elif status == "QUERY_RAISED":

        st.info(
            "Additional information is required for this claim."
        )

    # --------------------------------------------------------
    # Patient Information
    # --------------------------------------------------------

    st.subheader(
        "Patient Information"
    )

    patient_col1, patient_col2 = (
        st.columns(2)
    )

    with patient_col1:

        st.write(
            "**Patient ID**"
        )

        st.write(
            display_value(
                patient.get(
                    "patient_id"
                )
            )
        )

    with patient_col2:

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

    # --------------------------------------------------------
    # Clinical Details
    # --------------------------------------------------------

    st.subheader(
        "Treatment Details"
    )

    clinical_col1, clinical_col2 = (
        st.columns(2)
    )

    with clinical_col1:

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

    with clinical_col2:

        st.write(
            "**Procedure**"
        )

        st.write(
            display_value(
                clinical.get(
                    "procedure"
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

    # --------------------------------------------------------
    # Coverage
    # --------------------------------------------------------

    st.subheader(
        "Coverage"
    )

    coverage_col1, coverage_col2, coverage_col3 = (
        st.columns(3)
    )

    with coverage_col1:

        st.metric(
            "Sum Insured",
            money(
                policy.get(
                    "sum_insured_inr"
                )
            ),
        )

    with coverage_col2:

        st.metric(
            "Available Balance",
            money(
                policy.get(
                    "balance_sum_insured_inr"
                )
            ),
        )

    with coverage_col3:

        st.metric(
            "Requested Amount",
            money(
                decision.get(
                    "requested_amount_inr"
                )
            ),
        )

    # --------------------------------------------------------
    # Deductions
    # --------------------------------------------------------

    st.subheader(
        "Deductions"
    )

    deductions = as_list(
        decision.get(
            "deductions"
        )
    )

    if not deductions:

        st.success(
            "No deductions were applied."
        )

    else:

        rows = []

        for deduction in deductions:

            item = as_dict(
                deduction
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

    # --------------------------------------------------------
    # PED / Waiting Period
    # --------------------------------------------------------

    st.subheader(
        "Waiting Period Check"
    )

    ped = as_dict(
        decision.get(
            "ped_waiting_period_check"
        )
    )

    ped_col1, ped_col2 = (
        st.columns(2)
    )

    with ped_col1:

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

    with ped_col2:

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

    # --------------------------------------------------------
    # Fraud
    # --------------------------------------------------------

    st.subheader(
        "Fraud & Anomaly Check"
    )

    fraud = as_dict(
        decision.get(
            "fraud_risk_assessment"
        )
    )

    risk_level = str(
        fraud.get(
            "risk_level",
            "",
        )
    ).upper()

    if risk_level == "LOW":

        st.success(
            "Low risk — no significant anomaly identified."
        )

    elif risk_level == "MEDIUM":

        st.warning(
            "Medium risk — review recommended."
        )

    elif risk_level == "HIGH":

        st.error(
            "High risk — further review required."
        )

    else:

        st.info(
            display_value(
                fraud.get(
                    "risk_level"
                )
            )
        )

    flags = as_list(
        fraud.get(
            "anomaly_flags"
        )
    )

    if flags:

        for flag in flags:

            if isinstance(
                flag,
                dict,
            ):

                st.warning(
                    flag.get(
                        "description",
                        str(flag),
                    )
                )

            else:

                st.warning(
                    str(flag)
                )

    else:

        st.success(
            "No anomaly flags identified."
        )

    # --------------------------------------------------------
    # Policy References
    # --------------------------------------------------------

    citations = as_list(
        decision.get(
            "policy_citations"
        )
    )

    if citations:

        with st.expander(
            "Policy References"
        ):

            for citation in citations:

                st.write(
                    f"• {citation}"
                )


# ============================================================
# OPTION 2
# PATIENT MEMORY / PAST RECORDS
# ============================================================

def render_patient_memory(
    result: dict[str, Any],
) -> None:

    st.header(
        "Patient Memory & Past Records"
    )

    memory_state = get_memory(
        result
    )

    if not memory_state:

        st.info(
            "No past patient records are available."
        )

        return

    # --------------------------------------------------------
    # Current Coverage
    # --------------------------------------------------------

    st.subheader(
        "Current Coverage"
    )

    col1, col2, col3 = (
        st.columns(3)
    )

    with col1:

        st.metric(
            "Sum Insured",
            money(
                memory_state.get(
                    "sum_insured_inr"
                )
            ),
        )

    with col2:

        st.metric(
            "Available Balance",
            money(
                memory_state.get(
                    "policy_balance_inr"
                )
            ),
        )

    with col3:

        st.metric(
            "Latest Claim",
            display_value(
                memory_state.get(
                    "latest_claim_id"
                )
            ),
        )

    # --------------------------------------------------------
    # PEDs
    # --------------------------------------------------------

    st.subheader(
        "Recorded Pre-existing Conditions"
    )

    peds = as_list(
        memory_state.get(
            "declared_peds"
        )
    )

    if not peds:

        st.info(
            "No declared pre-existing conditions recorded."
        )

    else:

        for ped in peds:

            st.write(
                f"• {ped}"
            )

    # --------------------------------------------------------
    # Claim History
    # --------------------------------------------------------

    st.subheader(
        "Past Claim Records"
    )

    claim_history = as_list(
        memory_state.get(
            "claim_history"
        )
    )

    if not claim_history:

        st.info(
            "No previous claims found."
        )

        return

    rows = []

    for claim in claim_history:

        item = as_dict(
            claim
        )

        rows.append(
            {
                "Claim Number": item.get(
                    "claim_id",
                    "—",
                ),
                "Status": item.get(
                    "claim_status",
                    item.get(
                        "status",
                        "—",
                    ),
                ),
                "Requested Amount": money(
                    item.get(
                        "requested_amount_inr",
                        item.get(
                            "amount_inr",
                            0,
                        ),
                    )
                ),
                "Approved Amount": money(
                    item.get(
                        "approved_amount_inr",
                        0,
                    )
                ),
                "Date": item.get(
                    "claim_date",
                    item.get(
                        "date",
                        "—",
                    ),
                ),
            }
        )

    st.dataframe(
        rows,
        use_container_width=True,
        hide_index=True,
    )


# ============================================================
# OPTION 3
# POLICY & COVERAGE
# ============================================================

def render_policy_coverage(
    claim_data: dict[str, Any],
    result: dict[str, Any],
) -> None:

    st.header(
        "Policy & Coverage"
    )

    policy = as_dict(
        claim_data.get(
            "policy"
        )
    )

    decision = get_decision(
        result
    )

    memory = get_memory(
        result
    )

    # --------------------------------------------------------
    # Coverage Summary
    # --------------------------------------------------------

    col1, col2, col3 = (
        st.columns(3)
    )

    with col1:

        st.metric(
            "Sum Insured",
            money(
                policy.get(
                    "sum_insured_inr",
                    memory.get(
                        "sum_insured_inr"
                    ),
                )
            ),
        )

    with col2:

        st.metric(
            "Available Balance",
            money(
                policy.get(
                    "balance_sum_insured_inr",
                    memory.get(
                        "policy_balance_inr"
                    ),
                )
            ),
        )

    with col3:

        st.metric(
            "Approved Amount",
            money(
                decision.get(
                    "approved_amount_inr"
                )
            ),
        )

    # --------------------------------------------------------
    # Policy Terms
    # --------------------------------------------------------

    st.subheader(
        "Policy Terms"
    )

    policy_fields = [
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
            "Room Rent Cap (%)",
            "room_rent_cap_percent",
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

    rows = []

    for label, key in policy_fields:

        if key in policy:

            rows.append(
                {
                    "Policy Term": label,
                    "Value": display_value(
                        policy.get(
                            key
                        )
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
            "No additional policy terms available."
        )

    # --------------------------------------------------------
    # Policy Clauses
    # --------------------------------------------------------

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

            st.markdown(
                f"- {citation}"
            )

    # --------------------------------------------------------
    # Policy-Based Deductions
    # --------------------------------------------------------

    deductions = as_list(
        decision.get(
            "deductions"
        )
    )

    if deductions:

        st.subheader(
            "Policy-Based Deductions"
        )

        for deduction in deductions:

            item = as_dict(
                deduction
            )

            with st.container(
                border=True
            ):

                st.write(
                    f"**{item.get('category', 'Deduction')}**"
                )

                st.write(
                    f"Amount: **{money(item.get('amount_inr'))}**"
                )

                st.write(
                    display_value(
                        item.get(
                            "description"
                        )
                    )
                )

                st.caption(
                    "Reference: "
                    + display_value(
                        item.get(
                            "clause_reference"
                        )
                    )
                )


# ============================================================
# OPTION 4
# FRAUD & CLINICAL CHECKS
# ============================================================

def render_fraud_checks(
    result: dict[str, Any],
) -> None:

    st.header(
        "Fraud & Clinical Checks"
    )

    decision = get_decision(
        result
    )

    # --------------------------------------------------------
    # Fraud Risk
    # --------------------------------------------------------

    fraud = as_dict(
        decision.get(
            "fraud_risk_assessment"
        )
    )

    risk = str(
        fraud.get(
            "risk_level",
            "",
        )
    ).upper()

    st.subheader(
        "Fraud Risk"
    )

    if risk == "LOW":

        st.success(
            "LOW"
        )

    elif risk == "MEDIUM":

        st.warning(
            "MEDIUM"
        )

    elif risk == "HIGH":

        st.error(
            "HIGH"
        )

    else:

        st.info(
            display_value(
                fraud.get(
                    "risk_level"
                )
            )
        )

    # --------------------------------------------------------
    # Anomalies
    # --------------------------------------------------------

    flags = as_list(
        fraud.get(
            "anomaly_flags"
        )
    )

    st.subheader(
        "Anomaly Flags"
    )

    if not flags:

        st.success(
            "No anomaly flags identified."
        )

    else:

        for index, flag in enumerate(
            flags,
            start=1,
        ):

            if isinstance(
                flag,
                dict,
            ):

                title = (
                    flag.get(
                        "type"
                    )
                    or flag.get(
                        "category"
                    )
                    or f"Anomaly {index}"
                )

                description = (
                    flag.get(
                        "description"
                    )
                    or flag.get(
                        "reason"
                    )
                    or str(flag)
                )

                with st.expander(
                    str(title)
                ):

                    st.write(
                        description
                    )

            else:

                st.warning(
                    str(flag)
                )

    # --------------------------------------------------------
    # PED / Waiting Period
    # --------------------------------------------------------

    st.subheader(
        "Clinical / Waiting Period Check"
    )

    ped = as_dict(
        decision.get(
            "ped_waiting_period_check"
        )
    )

    rows = [
        {
            "Check": "PED Detected",
            "Result": display_value(
                ped.get(
                    "ped_detected"
                )
            ),
        },
        {
            "Check": "Claim Related to PED",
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
    ]

    st.dataframe(
        rows,
        use_container_width=True,
        hide_index=True,
    )

    # --------------------------------------------------------
    # Guardrail Validation
    # --------------------------------------------------------

    validation = decision.get(
        "guardrails_validation_status"
    )

    st.subheader(
        "Decision Validation"
    )

    if str(
        validation
    ).upper() == "PASSED":

        st.success(
            "Claim decision passed validation."
        )

    else:

        st.warning(
            display_value(
                validation
            )
        )


# ============================================================
# MAIN USER APPLICATION
# ============================================================

def main() -> None:

    # ========================================================
    # HEADER
    # ========================================================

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
    # PATIENT SELECTION
    # ========================================================

    st.subheader(
        "Find Your Claim"
    )

    st.write(
        "Select your Patient ID to view your claims."
    )

    patient_ids = get_patient_ids()

    if not patient_ids:

        st.warning(
            "No patients are available."
        )

        return

    selected_patient_id = st.selectbox(
        "Patient ID",
        options=patient_ids,
        index=None,
        placeholder="Select Patient ID",
    )

    if not selected_patient_id:

        st.info(
            "Please select a Patient ID to continue."
        )

        return

    # ========================================================
    # FIND CLAIMS
    # ========================================================

    matching_claims = get_claims_for_patient(
        selected_patient_id
    )

    if not matching_claims:

        st.error(
            "No claims were found for the selected Patient ID."
        )

        return

    # ========================================================
    # CLAIM SELECTION
    # ========================================================

    if len(matching_claims) > 1:

        st.subheader(
            "Select Claim"
        )

        labels = [
            claim_display_name(
                claim_dir
            )
            for claim_dir in matching_claims
        ]

        selected_index = st.selectbox(
            "Claims for this Patient",
            range(
                len(matching_claims)
            ),
            format_func=lambda index:
                labels[index],
        )

        selected_claim = (
            matching_claims[
                selected_index
            ]
        )

    else:

        selected_claim = (
            matching_claims[0]
        )

    # ========================================================
    # LOAD CLAIM
    # ========================================================

    claim_data = load_claim_json(
        selected_claim
    )

    claim_id = claim_data.get(
        "claim_id",
        selected_claim.name,
    )

    patient = as_dict(
        claim_data.get(
            "patient"
        )
    )

    patient_id = patient.get(
        "patient_id",
        "—",
    )

    # ========================================================
    # CLAIM BANNER
    # ========================================================

    st.markdown(
        f"""
        <div class="claim-banner">
            <strong>Claim:</strong> {claim_id}
            &nbsp;&nbsp;|&nbsp;&nbsp;
            <strong>Patient:</strong> {patient_id}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ========================================================
    # RUN EXISTING WORKFLOW
    # ========================================================

    with st.spinner(
        "Loading claim information..."
    ):

        try:

            result = execute_claim(
                str(
                    selected_claim
                )
            )

        except Exception as exc:

            st.error(
                "Unable to load this claim."
            )

            st.exception(
                exc
            )

            return

    # ========================================================
    # SIDEBAR SERVICES
    # ========================================================

    st.sidebar.title(
        "Claim Services"
    )

    st.sidebar.caption(
        f"Claim: {claim_id}"
    )

    st.sidebar.divider()

    selected_option = st.sidebar.radio(
        "What would you like to view?",
        [
            "Claim Details",
            "Patient Memory / Past Records",
            "Policy & Coverage",
            "Fraud & Clinical Checks",
        ],
    )

    # ========================================================
    # OPTION ROUTING
    # ========================================================

    if selected_option == "Claim Details":

        render_claim_details(
            claim_data,
            result,
        )

    elif selected_option == "Patient Memory / Past Records":

        render_patient_memory(
            result
        )

    elif selected_option == "Policy & Coverage":

        render_policy_coverage(
            claim_data,
            result,
        )

    elif selected_option == "Fraud & Clinical Checks":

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
