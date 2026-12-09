# Multi_Cancer_DigitalTwin
# Multi-Cancer Explainable Digital Twin Framework

A research-oriented full-stack platform for exploring patient-level **Multi-Cancer Digital Twins** across **Breast, Lung, Oral, Cervical, and Colon** cancers. It integrates structured clinical records, medical PDF processing (EasyOCR + BioBERT), simulated wearable telemetry anomaly detection, survival/recurrence modeling (DeepSurv, XGBoost, SHAP), and a dual-source LangChain RAG assistant.

> **Research & Safety Disclaimer:** All bundled patient profiles, clinical events, PDF reports, and wearable readings in `Data/patient_dataset/` are **synthetic/fabricated** for software demonstration only. They are **not** real patient records, **not** clinically validated, and **must not** be used for medical advice, diagnosis, treatment decisions, or training clinical prediction models.

---

## Key Features

- **Patient Registry & Digital Twin Aggregation:** Unified longitudinal patient view combining demographics, cancer stage/histology, biomarkers, lab results, clinical events, reports, and monitoring telemetry.
- **Cancer Category Management:** Groups stored records across five supported cancer categories (*Breast, Lung, Oral, Cervical, Colon*).
- **Medical Report OCR & Clinical NLP:** Renders uploaded or bundled PDFs/images with PyMuPDF, extracts text via **EasyOCR**, and parses oncology biomarkers/labs using **BioBERT** (`dmis-lab/biobert-base-cased-v1.2`) and structured clinical rules.
- **Wearable Monitoring & Anomaly Detection:** Ingests simulated wearable vitals (`heart_rate`, `spo2`, `steps`, `activity_minutes`) and flags outliers using **Isolation Forest** (with a modular sensor adapter interface).
- **Survival, Recurrence & Explainability (XAI):**
  - **DeepSurv** (PyTorch Cox Proportional Hazards neural network) for survival risk modeling.
  - **XGBoost** classifier for recurrence prediction.
  - **SHAP** feature attribution explanations for trained models.
  - *Note:* Models start in `MODEL_NOT_TRAINED` demonstration mode until trained on an external governed CSV cohort (synthetic demo patients are never used for training).
- **Dual-Source RAG Chatbot:** LangChain + FAISS assistant combining `Data/Knowledge_base/Cancer_KB.pdf` (`all-MiniLM-L6-v2` embeddings) with patient-specific Digital Twin evidence. Runs locally in evidence-grounded mode by default (`LLM_PROVIDER=none`), with optional **OpenAI** or **Ollama** synthesis.

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, SQLAlchemy, Alembic (SQLite default; PostgreSQL supported)
- **AI / ML / NLP:** PyTorch, XGBoost, scikit-learn, SHAP, HuggingFace Transformers (BioBERT), Sentence-Transformers, EasyOCR, PyMuPDF, LangChain, FAISS
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS v4, Recharts, Lucide React

---

## Repository Structure

```text
Multi_Cancer_DigitalTwin/
├── .env.example                 # Environment configuration template
├── Data/
│   ├── Knowledge_base/
│   │   └── Cancer_KB.pdf        # General oncology knowledge base for RAG
│   └── patient_dataset/         # 10 synthetic patients, 30 PDFs, 70 wearable rows
├── backend/
│   ├── alembic.ini              # Alembic migration config
│   ├── migrations/              # Alembic migration scripts & versions/
│   ├── requirements.txt         # Python dependencies
│   ├── tests/                   # Backend unit tests (pytest)
│   ├── uploads/                 # Uploaded medical reports
│   └── app/
│       ├── api/                 # FastAPI routers
│       ├── core/                # Settings, logging, security helpers
│       ├── database/            # SQLAlchemy engine, session, init_db
│       ├── digital_twin/        # Patient twin state aggregator
│       ├── ml/                  # DeepSurv, XGBoost, SHAP, Isolation Forest
│       ├── models/              # ORM entities
│       ├── ocr/                 # PDF renderer, EasyOCR, BioBERT extractor
│       ├── rag/                 # KB ingestor, patient retriever, RAG router/chatbot
│       ├── schemas/             # Pydantic schemas
│       └── services/            # Business logic & dataset importer
├── frontend/
│   ├── package.json             # Frontend scripts & dependencies
│   ├── vite.config.ts           # Vite dev server (proxies /api -> 127.0.0.1:8000)
│   └── src/
│       ├── components/          # Layout, workflow panels, status badges
│       ├── pages/               # 12 dashboard & clinical workflow pages
│       ├── services/            # Typed API client
│       └── types/               # TypeScript interfaces
├── models/                      # Saved ML artifacts & FAISS vector store
├── scripts/
│   ├── import_patients.py       # CLI: initialize DB & import synthetic patients/events
│   ├── import_wearable_data.py  # CLI: import simulated wearable CSV readings
│   └── ingest_knowledge_base.py # CLI: build FAISS vector store from Cancer_KB.pdf
└── tests/                       # End-to-end API integration tests (pytest)
```

---

## Windows Setup & Execution

### Prerequisites

- **Python 3.12** (recommended for PyTorch, EasyOCR, FAISS, XGBoost, and SHAP wheel compatibility)
- **Node.js 20+** and **npm**
- **Git** (if cloning behind a corporate/TLS proxy where `schannel` fails, use `git -c http.sslBackend=openssl clone ...`)

### 0. Clone the Repository

```powershell
git clone https://github.com/sriharshitha06/Multi_Cancer_DigitalTwin.git
cd Multi_Cancer_DigitalTwin
```

If Git reports a certificate-chain error behind a proxy, retry the clone with OpenSSL:

```powershell
git -c http.sslBackend=openssl clone https://github.com/sriharshitha06/Multi_Cancer_DigitalTwin.git
cd Multi_Cancer_DigitalTwin
```

### 1. Backend Setup (`backend\.venv`)

From the project root in PowerShell:

```powershell
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade pip
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Verify core Python imports:

```powershell
backend\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); import numpy, pandas, scipy, sklearn, xgboost, shap, torch, transformers, sentence_transformers, easyocr, cv2, fitz, pypdf, faiss, langchain, fastapi, sqlalchemy, alembic, app.main; print('IMPORTS_OK')"
```

The defaults run the synthetic demo locally with SQLite and `LLM_PROVIDER=none`. To make the development login settings explicit, copy the example environment file from the project root:

```powershell
Copy-Item .env.example .env
```

The example sets `APP_ENV=development`, `ADMIN_USERNAME=hospital-admin`, and `ADMIN_PASSWORD=admin`. Keep `.env` local and do not commit it. If you change `DATABASE_URL` to a relative SQLite path, run commands from the project root so it resolves consistently.

### Authentication and Patient Access

The application has one shared hospital staff/admin login and a separate login for each patient. For the synthetic local development dataset, the defaults are:

- Hospital admin: username `hospital-admin`, password `admin`.
- Patient accounts: username and initial password are the same patient ID. The bundled IDs are `SYN-BR-001`, `SYN-BR-002`, `SYN-LU-001`, `SYN-LU-002`, `SYN-OR-001`, `SYN-OR-002`, `SYN-CE-001`, `SYN-CE-002`, `SYN-CO-001`, and `SYN-CO-002`.

These short demo credentials are allowed only with `APP_ENV=development`. Before deployment, set `APP_ENV=production`, a unique `ADMIN_PASSWORD` of at least 12 characters, and a stable high-entropy `AUTH_SECRET_KEY`. Patient passwords must also be at least 12 characters outside development. Do not use the demo credentials with real patient information.

In development, sign in with `hospital-admin` / `admin`. Patient demo accounts are provisioned automatically after the bundled patient dataset loads. Open **Patient Logins** to change a patient's initial password. Patients can view only their own dashboard, twin, reports, and monitoring data. Staff admin accounts can view and manage all patient records. Passwords are stored as salted PBKDF2 hashes.

This authentication layer is an application access control for the research prototype. Configure HTTPS, a stable secret, strong account lifecycle and recovery procedures, and review deployment security before using it with real patient information.

### 2. Database Migration & Initial Data Ingestion

Apply Alembic database migrations:

```powershell
Push-Location backend
.\.venv\Scripts\alembic.exe upgrade head
# (When modifying ORM models later, generate a new migration with:)
# .\.venv\Scripts\alembic.exe revision --autogenerate -m "describe_change"
Pop-Location
```

Populate the 10 synthetic patients, 30 PDF report links, 70 simulated wearable rows, and the FAISS vector store from `Data/Knowledge_base/Cancer_KB.pdf`:

```powershell
# Set HF_HUB_DISABLE_XET=1 if HuggingFace Xet Hub encounters TLS/proxy errors
$env:HF_HUB_DISABLE_XET = "1"
backend\.venv\Scripts\python.exe scripts\import_patients.py
backend\.venv\Scripts\python.exe scripts\import_wearable_data.py
backend\.venv\Scripts\python.exe scripts\ingest_knowledge_base.py
```

(Optional) Verify EasyOCR + BioBERT (`dmis-lab/biobert-base-cased-v1.2`) on a bundled PDF:

```powershell
$env:HF_HUB_DISABLE_XET = "1"
backend\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); from pathlib import Path; from app.ocr.easyocr_engine import run_easyocr; from app.ocr.biobert_extractor import process_with_biobert; ocr = run_easyocr(Path('Data/patient_dataset/reports/SYN-BR-001/SYN-BR-001_biopsy_report.pdf')); bio = process_with_biobert(ocr['extracted_text']); print(ocr['status'], bio['status'], bio['entities'])"
```

### 3. Frontend Setup

```powershell
Push-Location frontend
npm install
Pop-Location
```

### 4. Run Backend & Frontend Locally

After the migration and data import finish, start the FastAPI backend in Terminal 1 from the project root:

```powershell
$env:HF_HUB_DISABLE_XET = "1"
$env:PYTHONPATH = (Join-Path (Get-Location) "backend")
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Keep that terminal running. In Terminal 2, from the project root, start the React + Vite frontend:

```powershell
Push-Location frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open **http://127.0.0.1:5173/** and sign in with `hospital-admin` / `admin`. The first backend startup imports/verifies the bundled synthetic dataset and creates missing patient demo accounts. Each patient signs in with their ID as both username and initial password; the full ID list is in [Authentication and Patient Access](#authentication-and-patient-access). The frontend proxies `/api/*` requests to the backend at **http://127.0.0.1:8000**. API documentation is at **http://127.0.0.1:8000/docs**, and the health check is at **http://127.0.0.1:8000/api/health**.

### 5. Running Tests & Production Frontend Build

Run both the backend unit tests (`backend/tests/`) and API integration tests (`tests/`):

```powershell
backend\.venv\Scripts\pytest.exe backend\tests tests -v
```

Run the TypeScript check and Vite production bundle:

```powershell
Push-Location frontend
npx tsc --noEmit
npm run build
Pop-Location
```
