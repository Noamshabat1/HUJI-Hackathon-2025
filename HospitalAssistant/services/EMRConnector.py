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
from datetime import datetime, timedelta, timezone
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

    When the app comes with newer sample patients, it starts from them and
    keeps the earlier state next to it, as hospital_state.old.json.
    """

    def __init__(self, state_file: Optional[pathlib.Path] = None):
        self._sample_version: Optional[int] = None
        self.state_file = pathlib.Path(
            state_file or os.getenv("HOSPITAL_STATE_FILE") or DATA_DIR / "hospital_state.json"
        )

    def load(self) -> Dict[str, Any]:
        sample = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
        self._sample_version = sample["version"]
        if self.state_file.exists():
            state = json.loads(self.state_file.read_text(encoding="utf-8"))
            if state.get("sample_version") == self._sample_version:
                return state
            os.replace(self.state_file, self.state_file.with_suffix(".old.json"))
        return _move_to_now(sample)

    def save(self, hospital: Dict[str, Any]) -> None:
        # Write a temporary file first, so a crash can't leave half a file
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_file.with_suffix(".tmp")
        state = {"sample_version": self._sample_version, **hospital}
        temporary.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self.state_file)


def get_connector() -> EMRConnector:
    return DemoEMRConnector()


def _move_to_now(hospital: Dict[str, Any]) -> Dict[str, Any]:
    """
    Shift every sample time by the same amount, so the newest reading is from
    now. Appointments move by whole days and keep their hour on this computer's
    clock, so nobody has a visit in the middle of the night.
    """
    patients = [p for w in hospital["wards"] for p in w["patients"]]
    newest = max(datetime.fromisoformat(v["timestamp"]) for p in patients for v in p["vitals"])
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    shift = now - newest
    days = now.astimezone().date() - newest.date()

    def moved(time: str) -> str:
        return (datetime.fromisoformat(time) + shift).isoformat()

    def same_hour(time: str) -> str:
        clock_time = datetime.fromisoformat(time).replace(tzinfo=None) + days
        if clock_time.astimezone() <= now:
            clock_time += timedelta(days=1)
        return clock_time.astimezone(timezone.utc).isoformat()

    for patient in patients:
        patient["admitted_at"] = moved(patient["admitted_at"])
        for appointment in patient["appointments"]:
            appointment["time"] = same_hour(appointment["time"])
        for reading in patient["vitals"]:
            reading["timestamp"] = moved(reading["timestamp"])
        if "monitor" in patient:
            patient["monitor"]["start"] = moved(patient["monitor"]["start"])
    return hospital
