"""Unit tests for patient CRUD, patient_id security validation, and Digital Twin isolation."""

from fastapi import HTTPException
import pytest

from app.core.security import sanitize_filename, validate_patient_id, validate_report_upload
from app.digital_twin.aggregator import build_patient_digital_twin, update_patient_digital_twin
from app.schemas.schemas import DigitalTwinUpdateRequest, PatientCreate, PatientUpdate
from app.services import patient_service


def _make_patient_payload(patient_id: str, cancer_type: str = "Breast", biomarker_val: str = "Positive") -> PatientCreate:
    return PatientCreate(
        patient_id=patient_id,
        age=54,
        sex="Female",
        cancer_type=cancer_type,
        diagnosis_date="2025-01-10",
        stage="Stage II",
        site="Left breast",
        histology="Invasive ductal carcinoma",
        symptoms=["Fatigue"],
        medical_history=["Hypertension"],
        biomarkers={"ER": biomarker_val},
        is_synthetic=True,
    )


def test_patient_id_validation_and_sanitization():
    assert validate_patient_id("  SYN-BR-001 ") == "SYN-BR-001"
    with pytest.raises(HTTPException) as exc:
        validate_patient_id("../etc/passwd")
    assert exc.value.status_code == 400

    assert sanitize_filename("../../evil report?.pdf") == "evil_report_.pdf"
    with pytest.raises(HTTPException) as bad_ext:
        validate_report_upload("payload.exe", 1024, max_size_mb=10)
    assert bad_ext.value.status_code == 400


def test_patient_crud_lifecycle(db_session):
    created = patient_service.create_patient(db_session, _make_patient_payload("TEST-PT-001"))
    assert created.patient_id == "TEST-PT-001"
    assert len(created.biomarkers) == 1

    # Duplicate creation fails with 409
    with pytest.raises(HTTPException) as dup:
        patient_service.create_patient(db_session, _make_patient_payload("TEST-PT-001"))
    assert dup.value.status_code == 409

    # List & filter
    listed = patient_service.list_patients(db_session, search="TEST-PT", cancer_type="Breast")
    assert len(listed) == 1
    assert listed[0].patient_id == "TEST-PT-001"

    # Update
    updated = patient_service.update_patient(
        db_session, "TEST-PT-001", PatientUpdate(stage="Stage IIIA", symptoms=["Fatigue", "Pain"])
    )
    assert updated.stage == "Stage IIIA"
    assert updated.symptoms == ["Fatigue", "Pain"]

    # Delete cascades
    patient_service.delete_patient(db_session, "TEST-PT-001")
    with pytest.raises(HTTPException) as missing:
        patient_service.get_patient_or_404(db_session, "TEST-PT-001")
    assert missing.value.status_code == 404


def test_strict_patient_id_digital_twin_isolation_and_updates(db_session):
    patient_service.create_patient(
        db_session, _make_patient_payload("ISO-A-001", cancer_type="Breast", biomarker_val="ER-Alpha-99%")
    )
    patient_service.create_patient(
        db_session, _make_patient_payload("ISO-B-002", cancer_type="Lung", biomarker_val="EGFR-Exon19-Del")
    )

    update_patient_digital_twin(
        db_session,
        "ISO-A-001",
        DigitalTwinUpdateRequest(
            stage="Stage IIB",
            new_biomarker={"name": "HER2", "value": "Negative", "date": "2025-02-01"},
            new_observation={"observation_type": "Lab: Hemoglobin", "value": "11.8", "unit": "g/dL"},
            new_treatment={"event_date": "2025-01-20", "description": "Lumpectomy for ISO-A-001"},
            new_followup={"followup_date": "2025-03-01", "description": "Post-op check for ISO-A-001"},
        ),
    )

    twin_a = build_patient_digital_twin(db_session, "ISO-A-001")
    twin_b = build_patient_digital_twin(db_session, "ISO-B-002")

    # Verify Patient A updates
    assert twin_a.overview["stage"] == "Stage IIB"
    assert any(b["name"] == "HER2" for b in twin_a.clinical_profile["biomarkers"])
    assert len(twin_a.clinical_profile["observations_and_labs"]) == 1
    assert len(twin_a.treatment_and_followup["treatments"]) == 1
    assert len(twin_a.treatment_and_followup["followups"]) == 1
    timeline_dates = [item["date"] for item in twin_a.treatment_and_followup["clinical_timeline"]]
    assert timeline_dates == sorted(timeline_dates)

    # Verify strict isolation: Patient B has zero records from Patient A
    assert twin_b.overview["cancer_type"] == "Lung"
    assert twin_b.overview["stage"] == "Stage II"
    b_biomarker_vals = [b["value"] for b in twin_b.clinical_profile["biomarkers"]]
    assert b_biomarker_vals == ["EGFR-Exon19-Del"]
    assert twin_b.clinical_profile["observations_and_labs"] == []
    assert twin_b.treatment_and_followup["treatments"] == []
    assert twin_b.treatment_and_followup["followups"] == []
