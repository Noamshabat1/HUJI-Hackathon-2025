"""
Patient Entity
Aggregates demographics, vitals, medical details, language, and social profile.

Key public methods
------------------
get_current_vitals()      -> List[VitalSign]  (the latest reading of each type)
update_status()           -> 'urgent' | 'pending' | 'ready_for_discharge'
compute_risk_score()      -> float (0-1)
"""

from __future__ import annotations
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from entities.MonitorRecording import MonitorRecording
from entities.VitalSign import VitalSign
from entities.SocialProfile import SocialProfile

# How far an abnormal reading has to move the wrong way, and in how long, to
# count as getting worse. The BTS asks for a check when oxygen falls by 3 or more
_WORSENING_STEP = {"BP": 30, "HR": 20, "RR": 6, "SpO2": 3, "Temp": 1}
_WORSENING_TIME = timedelta(hours=12)


class Patient:
    """Domain object representing a single hospitalised patient."""

    # --- ctor ----------------------------------------------------------------
    def __init__(
            self,
            patient_id: str,
            name: str,
            age: int,
            ward_id: str,
            preferred_language: str,
            room: str,
            reason: str,
            social_profile: Optional[SocialProfile] = None,
            assigned_staff: Optional[List[str]] = None,
            conditions: Optional[List[str]] = None,
            medications: Optional[List[str]] = None,
            allergies: Optional[List[str]] = None,
            pending_items: Optional[List[Dict[str, str]]] = None,
            appointments: Optional[List[Dict[str, str]]] = None,
            admitted_at: Optional[str] = None
    ):
        self.patient_id = patient_id
        self.room = room
        self.name = name
        self.age = age
        self.ward_id = ward_id
        self.preferred_language = preferred_language
        self.reason = reason
        self.social_profile = social_profile or SocialProfile.default()
        self.assigned_staff: List[str] = assigned_staff or []
        self.vitals: List[VitalSign] = []
        self.monitor: Optional[MonitorRecording] = None  # only for patients who were on a monitor
        # None means "not recorded", which is not the same as an empty list
        self.conditions = conditions
        self.medications = medications
        self.allergies = allergies
        # What the patient is still waiting for: [{item_id, what, role}]
        self.pending_items = pending_items or []
        self.appointments = appointments or []  # [{what, time}]
        self.admitted_at = admitted_at or datetime.now(timezone.utc).isoformat()

    # ------------------------------------------------------------------------
    # Simple getters
    # ------------------------------------------------------------------------
    def get_current_vitals(self) -> List[VitalSign]:
        """Return the latest reading of each vital-sign type."""
        latest = {}
        for reading in sorted(self.vitals, key=lambda v: v.taken_at()):
            latest[reading.type] = reading
        return list(latest.values())

    def abnormal_vitals(self) -> List[VitalSign]:
        """The latest readings that are outside their normal range."""
        return [v for v in self.get_current_vitals() if not v.is_within_normal_range()]

    def worsening_vitals(self) -> List[str]:
        """
        Types whose latest reading is abnormal and clearly worse than at the
        start of the last 12 hours. Sick patients are measured more often, so
        this goes by time and not by the number of readings.
        """
        worse = []
        for latest in self.abnormal_vitals():
            since = latest.taken_at() - _WORSENING_TIME
            recent = [v for v in self.vitals if v.type == latest.type and v.taken_at() >= since]
            earliest = min(recent, key=lambda v: v.taken_at())
            if latest.moved_away_since(earliest) >= _WORSENING_STEP.get(latest.type, float("inf")):
                worse.append(latest.type)
        return worse

    def complete_item(self, item_id: str) -> Optional[Dict[str, str]]:
        """Take a finished item off the waiting list and return it."""
        for item in self.pending_items:
            if item["item_id"] == item_id:
                self.pending_items.remove(item)
                return item
        return None

    def discharge_blockers(self) -> List[Dict[str, str]]:
        """Every reason the patient can't go home yet, and who can solve it."""
        blockers = [{"kind": "item", **item} for item in self.pending_items]
        blockers += [
            {"kind": "vital", "what": f"{v.full_name()} is {v.display()}", "role": "Doctor"}
            for v in self.abnormal_vitals()
        ]
        if not self.vitals:
            blockers.append({"kind": "vital", "what": "No vitals recorded yet", "role": "Nurse"})
        if self.social_profile.needs_social_work_referral():
            blockers.append({"kind": "social", "what": "No support at home", "role": "Social worker"})
        return blockers

    def days_in_hospital(self) -> float:
        stay = datetime.now(timezone.utc) - datetime.fromisoformat(self.admitted_at.replace("Z", "+00:00"))
        return round(stay.total_seconds() / 86400, 1)

    def add_vitals(self, readings: List[VitalSign]) -> None:
        """Add new readings and keep the earlier ones for the charts."""
        self.vitals.extend(readings)

    # ------------------------------------------------------------------------
    # Derived helpers
    # ------------------------------------------------------------------------
    def update_status(self) -> str:
        abnormal = self.abnormal_vitals()
        if len(abnormal) >= 3 or any(v.is_critical() for v in abnormal) or self.worsening_vitals():
            return "urgent"
        if not self.discharge_blockers():
            return "ready_for_discharge"
        return "pending"

    # ------------------------------------------------------------------------
    # Risk scoring
    # ------------------------------------------------------------------------
    def compute_risk_score(self) -> float:
        """
        A simple rule-based score, not a trained model and not medical advice.

        • +0.15 if patient > 75
        • +0.10 per abnormal vital sign (latest readings, up to 3)
        • +0.10 if social profile still needs a social-work referral
        • Clamp to [0, 1]
        """
        score = 0.0

        # age penalty
        if self.age > 75:
            score += 0.15

        # vitals penalty
        score += 0.10 * min(len(self.abnormal_vitals()), 3)

        # new: social-readiness penalty
        if self.social_profile and self.social_profile.needs_social_work_referral():
            score += 0.10

        return round(min(score, 1.0), 2)

    def to_record(self) -> dict:
        """What is stored: only what was entered, never what the code works out."""
        record = {
            "patient_id": self.patient_id,
            "name": self.name,
            "age": self.age,
            "ward_id": self.ward_id,
            "preferred_language": self.preferred_language,
            "room": self.room,
            "reason": self.reason,
            "admitted_at": self.admitted_at,
            "assigned_staff": self.assigned_staff,
            "conditions": self.conditions,
            "medications": self.medications,
            "allergies": self.allergies,
            "pending_items": self.pending_items,
            "appointments": self.appointments,
            "social_profile": self.social_profile.to_dict(),
            "vitals": [v.to_dict() for v in self.vitals],
        }
        if self.monitor:
            record["monitor"] = self.monitor.to_record()
        return record

    def to_dict(self) -> dict:
        """The stored record plus everything worked out from it."""
        return {
            **self.to_record(),
            "status": self.update_status(),
            "risk_score": self.compute_risk_score(),
            "abnormal_vitals": [v.type for v in self.abnormal_vitals()],
            "worsening_vitals": self.worsening_vitals(),
            "blockers": self.discharge_blockers(),
            "days_in_hospital": self.days_in_hospital(),
        }

    @staticmethod
    def from_dict(data: dict) -> Patient:
        patient = Patient(
            patient_id=data["patient_id"],
            name=data["name"],
            age=data["age"],
            ward_id=data["ward_id"],
            preferred_language=data["preferred_language"],
            room=data.get("room", "N/A"),
            reason=data.get("reason", "N/A"),
            social_profile=SocialProfile(**data["social_profile"]),
            conditions=data.get("conditions"),
            medications=data.get("medications"),
            allergies=data.get("allergies"),
            pending_items=data.get("pending_items"),
            appointments=data.get("appointments"),
            admitted_at=data.get("admitted_at"),
        )

        patient.vitals = [
            VitalSign(
                timestamp=v["timestamp"],
                type=v["name"],
                value=v["value"],
                unit=v.get("unit", ""),  # fallback if old file has no "unit"
                diastolic=v.get("diastolic"),
            )
            for v in data.get("vitals", [])
        ]
        if data.get("monitor"):
            patient.monitor = MonitorRecording.from_record(data["monitor"])
        patient.assigned_staff = data.get("assigned_staff", [])
        return patient
