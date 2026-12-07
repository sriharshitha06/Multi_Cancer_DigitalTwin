"""CLI script to ingest Data/Knowledge_base/Cancer_KB.pdf into the FAISS vector store."""

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.rag.kb_ingestor import ingest_cancer_knowledge_base


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        summary = ingest_cancer_knowledge_base(db, force_rebuild=False)
        print(json.dumps(summary, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
