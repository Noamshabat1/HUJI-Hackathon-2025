"""The sample patients should read like real records, not like drawn lines."""
import json
from datetime import datetime, timedelta, timezone
from statistics import median

import pytest

from core.schemas import VITAL_UNITS, VitalSignCreate
from entities.MonitorRecording import EVERY_MINUTE
from entities.Patient import Patient
from services.EMRConnector import SAMPLE_FILE, DemoEMRConnector

RECORDS = [p for w in json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))["wards"] for p in w["patients"]]
every_patient = pytest.mark.parametrize("record", RECORDS, ids=[r["patient_id"] for r in RECORDS])

MONITORED = [r for r in RECORDS if "monitor" in r]
every_monitored_patient = pytest.mark.parametrize("record", MONITORED, ids=[r["patient_id"] for r in MONITORED])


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
    for kind in ("BP", "HR", "RR", "SpO2"):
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


def test_only_the_patients_who_need_it_are_on_a_monitor():
    assert 10 <= len(MONITORED) <= 20
    urgent = {r["patient_id"] for r in RECORDS if Patient.from_dict(r).update_status() == "urgent"}
    assert urgent <= {r["patient_id"] for r in MONITORED}


@every_monitored_patient
def test_the_recording_is_as_uneven_as_a_real_one(record):
    recording = Patient.from_dict(record).monitor.to_dict()
    assert len({len(recording[kind]) for kind in EVERY_MINUTE}) == 1
    # How much a real one-minute recording moves, from calm to a very irregular heart
    for kind, (least, most) in {"HR": (0.8, 9), "RR": (0.8, 4), "SpO2": (0.2, 1.2)}.items():
        values = recording[kind]
        steps = [abs(b - a) for a, b in zip(values, values[1:]) if a is not None and b is not None]
        assert least < sum(steps) / len(steps) < most, kind
        assert 0.6 * len(values) < sum(v is not None for v in values)
    assert None in recording["SpO2"]  # the finger sensor falls off sometimes
    for cuff in recording["BP"]:
        assert 25 <= cuff["value"] - cuff["diastolic"] <= 80


@every_monitored_patient
def test_the_recording_and_the_record_agree(record):
    patient = Patient.from_dict(record)
    recording = patient.monitor.to_dict()
    start, length = datetime.fromisoformat(recording["start"]), len(recording["HR"])
    assert datetime.fromisoformat(record["admitted_at"]) <= start
    cuffs = {c["minute"]: (c["value"], c["diastolic"]) for c in recording["BP"]}
    newest = max(times(record))
    checked = 0
    for v in patient.vitals:
        minute = round((v.taken_at() - start).total_seconds() / 60)
        if not 0 <= minute < length:
            continue
        checked += 1
        if v.type == "BP":
            assert cuffs[minute] == (v.value, v.diastolic)
        elif v.taken_at() == newest:
            assert recording[v.type][minute] == v.value
        else:
            around = [x for x in recording[v.type][max(0, minute - 3):minute + 4] if x is not None]
            assert abs(median(around) - v.value) <= 1
    assert checked


def test_first_load_moves_readings_to_now_and_keeps_visits_in_working_hours(tmp_path):
    now = datetime.now(timezone.utc)
    patients = [p for w in DemoEMRConnector(tmp_path / "state.json").load()["wards"] for p in w["patients"]]
    newest = max(datetime.fromisoformat(v["timestamp"]) for p in patients for v in p["vitals"])
    assert timedelta(0) <= now - newest < timedelta(minutes=2)
    for monitor in (p["monitor"] for p in patients if "monitor" in p):
        end = datetime.fromisoformat(monitor["start"]) + timedelta(minutes=len(monitor["HR"].split()) - 1)
        assert end <= newest
    for visit in (a for p in patients for a in p["appointments"]):
        time = datetime.fromisoformat(visit["time"]).astimezone()
        assert time > now - timedelta(minutes=2) and 8 <= time.hour < 18, visit
