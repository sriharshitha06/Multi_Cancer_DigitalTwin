"""CLI script to initialize DB and import the 10 synthetic patients and clinical events."""

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.services.data_importer import import_synthetic_patients_and_events


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        summary = import_synthetic_patients_and_events(db)
        print(json.dumps(summary, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
