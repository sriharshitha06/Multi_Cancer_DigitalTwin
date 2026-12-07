"""CLI script to import simulated wearable readings from Data/patient_dataset/wearable_readings.csv."""

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.services.data_importer import import_wearable_readings


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        summary = import_wearable_readings(db)
        print(json.dumps(summary, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
