# Data dictionary

## Patient profile (`patients.json`, `patients.csv`)
- `patient_id`: unique synthetic key; use as the primary linking key across all tables/files.
- `cancer_type`: Breast, Lung, Oral, Cervical, or Colon.
- `age`, `sex`: fictional demographics.
- `diagnosis_date`: fictional date in ISO-8601 `YYYY-MM-DD`.
- `stage`: illustrative text field only; not clinically validated.
- `site`, `histology`: fictional tumour descriptors.
- `biomarkers`: cancer-specific example fields; values may be missing/not tested.
- `symptoms`, `history`: fictional reported history.

## Clinical data
- `labs`: fictional lab observations with date, test, value, unit, and illustrative reference text.
- `treatments`: fictional consultation/treatment events; not recommendations.
- `followups`: fictional follow-up event notes; no real outcome labels are encoded.

## Wearable readings (`wearable_readings.csv`)
- `timestamp`: ISO-8601 timestamp with +05:30 offset.
- `heart_rate_bpm`: simulated heart rate value.
- `spo2_percent`: simulated oxygen saturation value.
- `steps`: simulated daily step count.
- `activity_minutes`: simulated activity minutes.
- `data_source`: always `SIMULATED_NOT_DEVICE_MEASURED`.

## Reports
Each patient has three PDFs:
- `*_biopsy_report.pdf`
- `*_pathology_report.pdf`
- `*_blood_report.pdf`

All PDFs include patient ID, document ID, and a prominent synthetic-data warning.
They are fictional OCR test documents, not actual clinical reports.

## Suggested relational mapping
- `patients(patient_id PK, ...)`
- `reports(report_id PK, patient_id FK, report_type, file_path, report_date)`
- `clinical_events(event_id PK, patient_id FK, event_type, event_date, description)`
- `wearable_readings(reading_id PK, patient_id FK, timestamp, heart_rate_bpm, spo2_percent, steps, activity_minutes, data_source)`

Do not derive clinical predictions from these demonstration records.
