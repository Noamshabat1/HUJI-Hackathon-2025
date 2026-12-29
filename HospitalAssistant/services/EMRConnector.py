"""
EMRConnector Service

Where patient records come from and where changes go.

DemoEMRConnector keeps them in files, starting from invented sample patients.
To use a real hospital system, write another EMRConnector and return it from
get_connector(). Nothing else has to change.
"""
import json
import os
import pathlib
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, Optional

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent / "data"
SAMPLE_FILE = DATA_DIR / "sample_hospital.json"


class EMRConnector(ABC):
    @abstractmethod
    def load(self) -> Dict[str, Any]:
        """Return the hospital: its wards, and the patients in each."""

    @abstractmethod
    def save(self, hospital: Dict[str, Any]) -> None:
        """Store the hospital after a change."""


class DemoEMRConnector(EMRConnector):
    """
    Reads the sample patients and saves changes in a separate file, so the
    sample file never changes. Delete the state file to start over.
    """

    def __init__(self, state_file: Optional[pathlib.Path] = None):
        self.state_file = pathlib.Path(
            state_file or os.getenv("HOSPITAL_STATE_FILE") or DATA_DIR / "hospital_state.json"
        )

    def load(self) -> Dict[str, Any]:
        if self.state_file.exists():
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        return _move_to_now(json.loads(SAMPLE_FILE.read_text(encoding="utf-8")))

    def save(self, hospital: Dict[str, Any]) -> None:
        # Write a temporary file first, so a crash can't leave half a file
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_file.with_suffix(".tmp")
        temporary.write_text(json.dumps(hospital, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self.state_file)


def get_connector() -> EMRConnector:
    return DemoEMRConnector()


def _move_to_now(hospital: Dict[str, Any]) -> Dict[str, Any]:
    """Shift every sample time by the same amount, so the newest reading is from now."""
    patients = [p for w in hospital["wards"] for p in w["patients"]]
    newest = max(datetime.fromisoformat(v["timestamp"]) for p in patients for v in p["vitals"])
    shift = datetime.now(timezone.utc).replace(second=0, microsecond=0) - newest

    def moved(time: str) -> str:
        return (datetime.fromisoformat(time) + shift).isoformat()

    for patient in patients:
        patient["admitted_at"] = moved(patient["admitted_at"])
        for appointment in patient["appointments"]:
            appointment["time"] = moved(appointment["time"])
        for reading in patient["vitals"]:
            reading["timestamp"] = moved(reading["timestamp"])
    return hospital
