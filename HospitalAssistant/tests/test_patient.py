from entities.SocialProfile import SocialProfile

NORMAL = {"BP": (110, 70), "HR": 72, "SpO2": 98}
BAD = {"BP": (150, 95), "HR": 120, "SpO2": 85}


def test_healthy_patient_is_ready(make_patient):
    patient = make_patient()
    assert patient.compute_risk_score() == 0
    assert patient.update_status() == "ready_for_discharge"


def test_risk_score_social_penalty(make_patient):
    """Patient without social support should get +0.10 penalty."""
    patient = make_patient()
    patient.social_profile = SocialProfile("alone", False, "Haifa")
    assert patient.compute_risk_score() == 0.10
    assert patient.update_status() == "pending"


def test_risk_score_counts_each_abnormal_vital_once(make_patient):
    assert make_patient([NORMAL, {**NORMAL, "HR": 140}]).compute_risk_score() == 0.10
    assert make_patient([BAD, BAD, BAD]).compute_risk_score() == 0.30


def test_risk_score_adds_age(make_patient):
    assert make_patient(age=76).compute_risk_score() == 0.15


def test_only_the_latest_reading_counts(make_patient):
    assert make_patient([BAD, NORMAL]).abnormal_vitals() == []
    # The order the readings were typed in doesn't matter
    patient = make_patient([BAD, NORMAL])
    patient.vitals.reverse()
    assert patient.abnormal_vitals() == []


def test_three_abnormal_vitals_are_urgent(make_patient):
    assert make_patient([BAD]).update_status() == "urgent"


def test_the_lower_blood_pressure_number_counts(make_patient):
    patient = make_patient([{**NORMAL, "BP": (115, 95)}])
    assert [v.display() for v in patient.abnormal_vitals()] == ["115/95 mmHg"]


def test_low_pressure_and_fever_are_abnormal(make_patient):
    assert make_patient([{**NORMAL, "BP": (83, 62)}]).update_status() == "pending"
    from entities.VitalSign import VitalSign
    assert not VitalSign("2026-01-01T00:00:00Z", "Temp", 38.9, "°C").is_within_normal_range()


def test_getting_worse_is_urgent_even_with_one_abnormal_vital(make_patient):
    patient = make_patient([{**NORMAL, "SpO2": s} for s in (97, 96, 94, 88)])
    assert patient.worsening_vitals() == ["SpO2"]
    assert patient.update_status() == "urgent"


def test_getting_better_is_not_getting_worse(make_patient):
    assert make_patient([{**NORMAL, "SpO2": s} for s in (85, 88, 91, 93)]).worsening_vitals() == []


def test_a_patient_with_no_vitals_is_never_ready(make_patient):
    patient = make_patient()
    patient.vitals = []
    assert patient.update_status() == "pending"
    assert patient.discharge_blockers()[0]["what"] == "No vitals recorded yet"


def test_a_pending_item_blocks_going_home_until_it_is_done(make_patient):
    patient = make_patient(pending_items=[{"item_id": "1", "what": "Blood test", "role": "Lab"}])
    assert patient.update_status() == "pending"
    assert patient.complete_item("1")["what"] == "Blood test"
    assert patient.complete_item("1") is None
    assert patient.update_status() == "ready_for_discharge"


def test_record_survives_saving(make_patient):
    from entities.Patient import Patient
    patient = make_patient([BAD, NORMAL], allergies=None, medications=[], conditions=["Asthma"])
    again = Patient.from_dict(patient.to_record())
    assert again.to_dict() == patient.to_dict()
    assert again.allergies is None and again.medications == []
