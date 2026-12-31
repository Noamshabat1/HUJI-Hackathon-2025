import json

import pytest

from core.database import HospitalDatabase
from services.EMRConnector import SAMPLE_FILE, DemoEMRConnector

NEW_PATIENT = {
    "patient_id": "N-1", "name": "Test Person", "age": 40, "ward_id": "C1",
    "preferred_language": "english", "room": "1A", "reason": "Fracture", "assigned_staff": [],
    "social_profile": {"living_situation": "family", "caregiver_available": True, "home_address": "Haifa"},
}


def find(database, status):
    return next(p for w in database.hospital.list_wards() for p in w.list_patients() if p.update_status() == status)


# ---------- Signing in ----------
@pytest.mark.parametrize("method,path", [
    ("get", "/hospital"), ("get", "/wards/A1"), ("get", "/patients/P-100"), ("get", "/patients/P-100/monitor"), ("post", "/patients"),
    ("post", "/patients/P-100/vitals"), ("post", "/patients/P-100/items/x/done"), ("delete", "/patients/P-100"),
    ("get", "/notifications"), ("post", "/notifications/read"), ("get", "/assistant"), ("post", "/chat"),
    ("post", "/logout"),
])
def test_nothing_opens_without_logging_in(visitor, method, path):
    assert visitor.request(method, path).status_code == 401
    assert visitor.request(method, path, headers={"Authorization": "Bearer made-up"}).status_code == 401


def test_wrong_details_are_refused(visitor):
    for username, password in [("doctor1", "wrong"), ("nobody", "password123"), ("doctor1", "")]:
        response = visitor.post("/login", json={"username": username, "password": password})
        assert (response.status_code, response.json()["detail"]) == (401, "Invalid username or password")


def test_login_never_returns_the_password(visitor):
    response = visitor.post("/login", json={"username": "doctor1", "password": "password123"})
    assert set(response.json()["user"]) == {"username", "name", "title", "function"}


def test_logout_ends_the_session(client):
    assert client.post("/logout").status_code == 204
    assert client.get("/hospital").status_code == 401


# ---------- Hospital ----------
def test_hospital_numbers_come_from_the_patients(client):
    data = client.get("/hospital").json()
    beds = sum(w["capacity"] for w in data["wards"])
    patients = [p for w in data["wards"] for p in w["patients"]]
    assert data["total_capacity"] == beds
    assert data["total_occupied"] == len(patients)
    assert data["total_free_beds"] == beds - len(patients)
    assert {p["status"] for p in patients} == {"urgent", "pending", "ready_for_discharge"}


def test_the_sample_file_holds_only_what_was_entered():
    data = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
    assert set(data) == {"about", "version", "hospital_id", "name", "wards"}
    for ward in data["wards"]:
        assert set(ward) == {"ward_id", "name", "capacity", "patients"}
        for patient in ward["patients"]:
            assert not {"status", "risk_score", "blockers"} & set(patient)
            assert patient["ward_id"] == ward["ward_id"]


def test_unknown_things_are_404(client):
    assert client.get("/patients/nope").status_code == 404
    assert client.get("/patients/nope/monitor").status_code == 404
    assert client.get("/wards/nope").status_code == 404
    assert client.post("/patients/nope/vitals", json=[{"name": "HR", "value": 70}]).status_code == 404
    assert client.delete("/patients/nope").status_code == 404
    assert client.post("/patients/P-100/items/nope/done").status_code == 404


def test_the_long_recording_comes_only_when_asked_for(client):
    assert "monitor" not in client.get("/hospital").text
    recording = client.get("/patients/P-121/monitor").json()
    assert len(recording["HR"]) == len(recording["RR"]) == len(recording["SpO2"]) > 1000
    assert None in recording["SpO2"] and recording["BP"][-1]["diastolic"] == 83
    assert client.get("/patients/P-106/monitor").json() is None  # stable, so staff check now and then


def test_the_screen_gets_the_ranges_the_alerts_use(client):
    ranges = client.get("/hospital").json()["normal_ranges"]
    assert ranges["RR"] == {"low": 12, "high": 20, "lower_low": None, "lower_high": None}
    assert (ranges["BP"]["high"], ranges["BP"]["lower_high"]) == (139, 89)


def test_every_screen_tells_the_same_story(client):
    """The chart's last point, the record, the bell, the discharge page and the chat."""
    messages = {n["patient_id"]: n["message"] for n in client.get("/notifications").json()}
    names = {"BP": "Blood pressure", "HR": "Heart rate", "RR": "Breathing rate", "SpO2": "Oxygen (SpO2)"}
    for patient in (p for w in client.get("/hospital").json()["wards"] for p in w["patients"]):
        latest = {v["name"]: v for v in sorted(patient["vitals"], key=lambda v: v["timestamp"])}
        reply = client.post("/chat", json={"patientId": patient["patient_id"], "message": "vitals"}).json()["reply"]
        blockers = " ".join(b["what"] for b in patient["blockers"])
        for kind, v in latest.items():
            number = f"{v['value']:g}" + (f"/{v['diastolic']:g}" if v["diastolic"] else "")
            assert f"{names[kind]}: {number}" in reply
            is_abnormal = kind in patient["abnormal_vitals"]
            assert (f"{names[kind]} is {number}" in blockers) == is_abnormal
            if patient["status"] == "urgent":
                assert (f"{names[kind]} {number}" in messages[patient["patient_id"]]) == is_abnormal


# ---------- Changes are saved ----------
def test_new_vitals_are_added_saved_and_reported(client, database, state_file):
    pid = find(database, "ready_for_discharge").patient_id
    before = len(client.get(f"/patients/{pid}").json()["vitals"])
    response = client.post(f"/patients/{pid}/vitals", json=[
        {"name": "BP", "value": 170, "diastolic": 100}, {"name": "HR", "value": 125}, {"name": "SpO2", "value": 84},
    ])
    assert response.json()["status"] == "urgent"
    assert len(response.json()["vitals"]) == before + 3
    assert HospitalDatabase(DemoEMRConnector(state_file)).patient(pid).update_status() == "urgent"
    newest = client.get("/notifications").json()[0]
    assert (newest["patient_id"], newest["role"], newest["read"]) == (pid, "Doctor", False)
    assert "Blood pressure 170/100 mmHg" in newest["message"]


@pytest.mark.parametrize("reading", [
    {"name": "SpO2", "value": 105}, {"name": "HR", "value": 0}, {"name": "HR", "value": -5},
    {"name": "RR", "value": 150}, {"name": "BP", "value": 120}, {"name": "BP", "value": 70, "diastolic": 120},
    {"name": "HR", "value": 70, "diastolic": 60}, {"name": "Mood", "value": 5},
])
def test_impossible_readings_are_refused(client, reading):
    assert client.post("/patients/P-100/vitals", json=[reading]).status_code == 422


def test_finishing_the_last_item_makes_the_patient_ready(client, state_file):
    patient = client.get("/patients/P-110").json()  # waits only for an X-ray report
    assert patient["status"] == "pending"
    item = patient["pending_items"][0]["item_id"]
    assert client.post(f"/patients/P-110/items/{item}/done").json()["status"] == "ready_for_discharge"
    assert client.post(f"/patients/P-110/items/{item}/done").status_code == 404
    messages = [n["message"] for n in client.get("/notifications").json()[:2]]
    assert messages == ["Ready to go home", "Done: Chest X-ray report"]
    assert HospitalDatabase(DemoEMRConnector(state_file)).patient("P-110").pending_items == []


def test_discharge_frees_the_bed_and_is_saved(client, database, state_file):
    pid = find(database, "ready_for_discharge").patient_id
    free = client.get("/hospital").json()["total_free_beds"]
    assert client.delete(f"/patients/{pid}").status_code == 200
    assert client.get("/hospital").json()["total_free_beds"] == free + 1
    assert HospitalDatabase(DemoEMRConnector(state_file)).hospital.find_patient(pid) is None


def test_a_patient_who_is_not_ready_stays(client, database):
    for status in ("urgent", "pending"):
        pid = find(database, status).patient_id
        assert client.delete(f"/patients/{pid}").status_code == 409
        assert client.get(f"/patients/{pid}").status_code == 200


def test_admitting(client):
    response = client.post("/patients", json=NEW_PATIENT)
    assert response.status_code == 201
    assert response.json()["allergies"] is None
    assert client.post("/patients", json=NEW_PATIENT).status_code == 409  # already here
    assert client.post("/patients", json={**NEW_PATIENT, "patient_id": "N-2", "ward_id": "nope"}).status_code == 404


def test_a_full_ward_takes_nobody(client):
    free = 12 - client.get("/wards/C1").json()["occupancy"]
    codes = [client.post("/patients", json={**NEW_PATIENT, "patient_id": f"N-{i}"}).status_code for i in range(free + 1)]
    assert codes == [201] * free + [409]


def test_the_sample_file_never_changes(client, database):
    before = SAMPLE_FILE.read_bytes()
    client.delete(f"/patients/{find(database, 'ready_for_discharge').patient_id}")
    assert SAMPLE_FILE.read_bytes() == before


def test_newer_sample_patients_replace_the_saved_ones_and_keep_a_copy(client, database, state_file):
    client.delete(f"/patients/{find(database, 'ready_for_discharge').patient_id}")
    assert DemoEMRConnector(state_file).load()["wards"] == database.hospital.to_record()["wards"]

    saved = json.loads(state_file.read_text(encoding="utf-8"))
    del saved["sample_version"]  # saved before the sample patients had a version
    state_file.write_text(json.dumps(saved), encoding="utf-8")
    assert HospitalDatabase(DemoEMRConnector(state_file)).hospital.total_occupancy() == 30
    old = json.loads(state_file.with_suffix(".old.json").read_text(encoding="utf-8"))
    assert sum(len(w["patients"]) for w in old["wards"]) == 29


# ---------- Notifications ----------
def test_urgent_patients_are_reported_on_the_first_start(client, database):
    urgent = {p.patient_id for w in database.hospital.list_wards() for p in w.list_patients() if p.update_status() == "urgent"}
    assert {n["patient_id"] for n in client.get("/notifications").json()} == urgent


def test_reading_notifications_counts_for_one_person_only(client, visitor):
    client.post("/notifications/read")
    assert all(n["read"] for n in client.get("/notifications").json())
    token = visitor.post("/login", json={"username": "nurse_john", "password": "securePassword"}).json()["token"]
    others = visitor.get("/notifications", headers={"Authorization": f"Bearer {token}"}).json()
    assert not any(n["read"] for n in others)
