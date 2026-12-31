"""The sample patients should read like real records, not like drawn lines."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from core.schemas import VITAL_UNITS, VitalSignCreate
from entities.Patient import Patient
from services.EMRConnector import SAMPLE_FILE, DemoEMRConnector

RECORDS = [p for w in json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))["wards"] for p in w["patients"]]
every_patient = pytest.mark.parametrize("record", RECORDS, ids=[r["patient_id"] for r in RECORDS])


def series(record, kind):
    return [v for v in record["vitals"] if v["name"] == kind]


def times(record):
    return sorted({datetime.fromisoformat(v["timestamp"]) for v in record["vitals"]})


@every_patient
def test_every_reading_is_possible_and_has_its_unit(record):
    for v in record["vitals"]:
        VitalSignCreate(name=v["name"], value=v["value"], diastolic=v.get("diastolic"))
        assert v["unit"] == VITAL_UNITS[v["name"]]
        if v["name"] == "BP":
            assert 25 <= v["value"] - v["diastolic"] <= 80


@every_patient
def test_every_round_measures_everything(record):
    for kind in ("BP", "HR", "SpO2"):
        assert [datetime.fromisoformat(v["timestamp"]) for v in series(record, kind)] == times(record)


@every_patient
def test_readings_go_up_and_down_like_real_ones(record):
    for kind in ("BP", "HR"):
        values = [v["value"] for v in series(record, kind)]
        steps = [b - a for a, b in zip(values, values[1:])]
        assert min(steps) < 0 < max(steps) or 0 in steps or len(steps) < 4, (kind, values)


@every_patient
def test_rounds_are_as_often_as_the_patient_needs(record):
    """NEWS2 asks for every 4 to 6 hours when little is wrong, and every hour when much is."""
    taken = times(record)
    gaps = [b - a for a, b in zip(taken, taken[1:])]
    assert datetime.fromisoformat(record["admitted_at"]) < taken[0]
    assert len(set(gaps)) > 1
    assert max(gaps) < timedelta(hours=7)
    if Patient.from_dict(record).update_status() == "urgent":
        assert gaps[-1] <= timedelta(hours=1, minutes=10)


@every_patient
def test_a_patient_who_can_go_home_has_normal_readings(record):
    patient = Patient.from_dict(record)
    if patient.update_status() == "ready_for_discharge":
        assert patient.abnormal_vitals() == [] and patient.pending_items == []


def test_first_load_moves_readings_to_now_and_keeps_visits_in_working_hours(tmp_path):
    now = datetime.now(timezone.utc)
    patients = [p for w in DemoEMRConnector(tmp_path / "state.json").load()["wards"] for p in w["patients"]]
    newest = max(datetime.fromisoformat(v["timestamp"]) for p in patients for v in p["vitals"])
    assert timedelta(0) <= now - newest < timedelta(minutes=2)
    for visit in (a for p in patients for a in p["appointments"]):
        time = datetime.fromisoformat(visit["time"]).astimezone()
        assert time > now - timedelta(minutes=2) and 8 <= time.hour < 18, visit
