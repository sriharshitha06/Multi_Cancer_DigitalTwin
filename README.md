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
│   ├── requirements.txt         # Python dependencies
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
└── scripts/
    ├── import_patients.py       # CLI: initialize DB & import synthetic patients/events
    ├── import_wearable_data.py  # CLI: import simulated wearable CSV readings
    └── ingest_knowledge_base.py # CLI: build FAISS vector store from Cancer_KB.pdf