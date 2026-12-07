"""Idempotent importer for the existing synthetic dataset in Data/patient_dataset."""

import csv
import json
import logging
from pathlib import Path
from typing import Any, Dict

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import (
    Biomarker,
    ClinicalObservation,
    FollowUpRecord,
    MedicalReport,
    Patient,
    TreatmentHistory,
    WearableReading,
)

logger = logging.getLogger(__name__)


def _infer_report_type(filename: str) -> str:
    lower = filename.lower()
    if "biopsy" in lower:
        return "biopsy"
    if "pathology" in lower:
        return "pathology"
    if "blood" in lower:
        return "blood"
    return "other"


def import_synthetic_patients_and_events(db: Session) -> Dict[str, int]:
    """Import patients, biomarkers, labs, treatments, followups, and dataset report mappings."""
    settings = get_settings()
    dataset_dir = settings.dataset_path
    patients_json_path = dataset_dir / "patients.json"
    events_json_path = dataset_dir / "clinical_events.json"
    reports_root = dataset_dir / "reports"

    if not patients_json_path.exists():
        raise FileNotFoundError(f"Missing dataset file: {patients_json_path}")

    with patients_json_path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)

    is_synthetic = bool(payload.get("synthetic_only", True))
    stats = {
        "patients_created": 0,
        "patients_existing": 0,
        "biomarkers_created": 0,
        "labs_created": 0,
        "treatments_created": 0,
        "followups_created": 0,
        "reports_linked": 0,
    }

    for entry in payload.get("patients", []):
        pid = entry["patient_id"]
        patient = db.get(Patient, pid)
        if patient is None:
            patient = Patient(
                patient_id=pid,
                age=int(entry["age"]),
                sex=entry["sex"],
                cancer_type=entry["cancer_type"],
                diagnosis_date=entry["diagnosis_date"],
                stage=entry.get("stage"),
                site=entry.get("site"),
                histology=entry.get("histology"),
                demographics={
                    "synthetic_note": "Synthetic demonstration record; not a real patient.",
                    "wearable_summary": entry.get("wearable_summary", {}),
                },
                symptoms=list(entry.get("symptoms", [])),
                medical_history=list(entry.get("history", [])),
                is_synthetic=is_synthetic,
            )
            db.add(patient)
            db.flush()
            stats["patients_created"] += 1
        else:
            stats["patients_existing"] += 1

        # Biomarkers
        existing_biomarkers = {
            (b.name, b.value)
            for b in db.query(Biomarker).filter(Biomarker.patient_id == pid).all()
        }
        for b_name, b_val in (entry.get("biomarkers") or {}).items():
            key = (str(b_name), str(b_val))
            if key not in existing_biomarkers:
                db.add(
                    Biomarker(
                        patient_id=pid,
                        name=str(b_name),
                        value=str(b_val),
                        date=entry.get("diagnosis_date"),
                        is_synthetic=is_synthetic,
                    )
                )
                existing_biomarkers.add(key)
                stats["biomarkers_created"] += 1

        # Labs (stored as ClinicalObservation)
        existing_labs = {
            (o.observation_type, o.value, o.observation_date)
            for o in db.query(ClinicalObservation).filter(ClinicalObservation.patient_id == pid).all()
        }
        for lab in entry.get("labs", []):
            obs_type = f"Lab: {lab['test']}"
            obs_val = str(lab["value"])
            obs_date = lab.get("date")
            if (obs_type, obs_val, obs_date) not in existing_labs:
                db.add(
                    ClinicalObservation(
                        patient_id=pid,
                        observation_type=obs_type,
                        value=obs_val,
                        unit=lab.get("unit"),
                        reference_range=lab.get("reference"),
                        observation_date=obs_date,
                        is_synthetic=is_synthetic,
                    )
                )
                existing_labs.add((obs_type, obs_val, obs_date))
                stats["labs_created"] += 1

        # Treatments from patients.json
        existing_treatments = {
            (t.event_date, t.description)
            for t in db.query(TreatmentHistory).filter(TreatmentHistory.patient_id == pid).all()
        }
        for tr in entry.get("treatments", []):
            key = (tr["date"], tr["event"])
            if key not in existing_treatments:
                db.add(
                    TreatmentHistory(
                        patient_id=pid,
                        event_date=tr["date"],
                        event_type="treatment_or_consultation",
                        description=tr["event"],
                        is_synthetic=is_synthetic,
                    )
                )
                existing_treatments.add(key)
                stats["treatments_created"] += 1

        # Follow-ups from patients.json
        existing_followups = {
            (f.followup_date, f.description)
            for f in db.query(FollowUpRecord).filter(FollowUpRecord.patient_id == pid).all()
        }
        for fu in entry.get("followups", []):
            key = (fu["date"], fu["status"])
            if key not in existing_followups:
                db.add(
                    FollowUpRecord(
                        patient_id=pid,
                        followup_date=fu["date"],
                        description=fu["status"],
                        is_synthetic=is_synthetic,
                    )
                )
                existing_followups.add(key)
                stats["followups_created"] += 1

        # Link existing report PDFs under Data/patient_dataset/reports/<PATIENT_ID>/
        patient_report_dir = reports_root / pid
        if patient_report_dir.exists():
            existing_reports = {
                r.file_name
                for r in db.query(MedicalReport).filter(MedicalReport.patient_id == pid).all()
            }
            for pdf_path in sorted(patient_report_dir.glob("*.pdf")):
                if pdf_path.name not in existing_reports:
                    rel_path = pdf_path.relative_to(settings.project_root).as_posix()
                    db.add(
                        MedicalReport(
                            patient_id=pid,
                            report_type=_infer_report_type(pdf_path.name),
                            document_id=pdf_path.stem.upper(),
                            file_name=pdf_path.name,
                            file_path=rel_path,
                            source_origin="dataset",
                            report_date=entry.get("diagnosis_date"),
                            processing_status="pending",
                            is_synthetic=is_synthetic,
                        )
                    )
                    stats["reports_linked"] += 1

    # Cross-check clinical_events.json to capture any events not already added
    if events_json_path.exists():
        with events_json_path.open("r", encoding="utf-8") as fh:
            events_data = json.load(fh)
        for ev in events_data:
            pid = ev["patient_id"]
            if db.get(Patient, pid) is None:
                continue
            if ev.get("event_type") == "follow_up":
                exists = (
                    db.query(FollowUpRecord)
                    .filter(
                        FollowUpRecord.patient_id == pid,
                        FollowUpRecord.followup_date == ev["date"],
                        FollowUpRecord.description == ev["description"],
                    )
                    .first()
                )
                if exists is None:
                    db.add(
                        FollowUpRecord(
                            patient_id=pid,
                            followup_date=ev["date"],
                            description=ev["description"],
                            is_synthetic=is_synthetic,
                        )
                    )
                    stats["followups_created"] += 1
            else:
                exists = (
                    db.query(TreatmentHistory)
                    .filter(
                        TreatmentHistory.patient_id == pid,
                        TreatmentHistory.event_date == ev["date"],
                        TreatmentHistory.description == ev["description"],
                    )
                    .first()
                )
                if exists is None:
                    db.add(
                        TreatmentHistory(
                            patient_id=pid,
                            event_date=ev["date"],
                            event_type=ev.get("event_type", "treatment_or_consultation"),
                            description=ev["description"],
                            is_synthetic=is_synthetic,
                        )
                    )
                    stats["treatments_created"] += 1

    db.commit()
    logger.info("Synthetic patient import summary: %s", stats)
    return stats


def import_wearable_readings(db: Session) -> Dict[str, int]:
    """Import simulated wearable readings from Data/patient_dataset/wearable_readings.csv."""
    settings = get_settings()
    csv_path = settings.dataset_path / "wearable_readings.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing wearable dataset file: {csv_path}")

    stats = {"readings_created": 0, "readings_skipped": 0}
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            pid = row["patient_id"].strip()
            ts = row["timestamp"].strip()
            if db.get(Patient, pid) is None:
                stats["readings_skipped"] += 1
                continue
            existing = (
                db.query(WearableReading)
                .filter(WearableReading.patient_id == pid, WearableReading.timestamp == ts)
                .first()
            )
            if existing is not None:
                stats["readings_skipped"] += 1
                continue
            db.add(
                WearableReading(
                    patient_id=pid,
                    timestamp=ts,
                    heart_rate=float(row["heart_rate_bpm"]),
                    spo2=float(row["spo2_percent"]),
                    steps=int(row["steps"]),
                    activity_minutes=int(row["activity_minutes"]),
                    data_source=row.get("data_source", "SIMULATED_NOT_DEVICE_MEASURED"),
                )
            )
            stats["readings_created"] += 1

    db.commit()
    logger.info("Wearable import summary: %s", stats)
    return stats


def run_initial_dataset_import(db: Session) -> Dict[str, Any]:
    """Run full idempotent import for patients, clinical events, reports, and wearable CSV."""
    p_stats = import_synthetic_patients_and_events(db)
    w_stats = import_wearable_readings(db)
    return {**p_stats, **w_stats}
