"""
NotificationService

Decides when staff should hear about a patient, and who should.

InAppChannel shows the message in the app. To also send it somewhere else,
like Slack or Teams, write another NotificationChannel and add it to the list
that NotificationService gets.
"""
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List

from entities.Hospital import Hospital
from entities.Patient import Patient

KEEP = 50  # older notifications are dropped


class NotificationChannel(ABC):
    @abstractmethod
    def send(self, notification: Dict[str, Any]) -> None:
        """Deliver one notification."""


class InAppChannel(NotificationChannel):
    """Keeps notifications with the hospital, so they are saved and shown in the app."""

    def __init__(self, hospital: Hospital):
        self.hospital = hospital

    def send(self, notification: Dict[str, Any]) -> None:
        self.hospital.notifications.insert(0, notification)
        del self.hospital.notifications[KEEP:]


class NotificationService:
    def __init__(self, channels: List[NotificationChannel]):
        self.channels = channels

    def notify(self, patient: Patient, role: str, message: str) -> None:
        notification = {
            "notification_id": uuid.uuid4().hex,
            "patient_id": patient.patient_id,
            "patient_name": patient.name,
            "room": patient.room,
            "role": role,
            "message": message,
            "time": datetime.now(timezone.utc).isoformat(),
            "read_by": [],
        }
        for channel in self.channels:
            channel.send(notification)

    def status_changed(self, patient: Patient, before: str) -> None:
        """Tell the right role when a change moves the patient to a new status."""
        now = patient.update_status()
        if now == before:
            return
        if now == "urgent":
            readings = [v for v in patient.abnormal_vitals()]
            message = "Needs attention: " + ", ".join(f"{v.type} {v.display()}" for v in readings)
            self.notify(patient, "Doctor", message)
        elif now == "ready_for_discharge":
            self.notify(patient, "Doctor", "Ready to go home")

    def item_finished(self, patient: Patient, item: Dict[str, str]) -> None:
        self.notify(patient, "Nurse", f"Done: {item['what']}")

    def discharged(self, patient: Patient) -> None:
        self.notify(patient, "Nurse", f"Went home, room {patient.room} is free")
