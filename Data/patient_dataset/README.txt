SYNTHETIC MULTI-CANCER DIGITAL TWIN DEMONSTRATION DATASET
========================================================

CONTENTS
- patients.json: complete patient profiles, biomarkers, symptoms, history, labs, treatments, follow-ups
- patients.csv: flat patient profile table for quick import
- clinical_events.json: treatment/consultation and follow-up event list
- wearable_readings.csv: 7 simulated daily readings per patient (70 rows total)
- reports/<PATIENT_ID>/: 3 synthetic PDFs per patient (biopsy, pathology, blood)
- data_dictionary.md: field definitions and implementation notes

COVERAGE
- 10 fictional patients: 2 each for Breast, Lung, Oral, Cervical, Colon
- 30 linked synthetic report PDFs
- 70 simulated wearable readings
- Every resource is linked by patient_id

IMPORTANT SAFETY / VALIDITY
Every patient, report, date, stage, biomarker, laboratory value, treatment event and wearable reading in this package is fabricated for software demonstration.
These files are NOT real patient records, NOT medical advice, NOT clinically validated and NOT suitable for clinical decision-making.
Do not use these fabricated outcomes or values to train, validate, or claim performance of survival or recurrence prediction models.
Use a separately curated, appropriately governed research cohort for model development and validation.
The stage and biomarker fields are illustrative placeholders and should not be interpreted as medically coherent staging or treatment recommendations.
