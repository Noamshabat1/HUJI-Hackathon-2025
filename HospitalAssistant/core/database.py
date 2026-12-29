"""
Every change to the hospital goes through here, so it is always saved.
Where it is saved is the connector's job, see services/EMRConnector.py.
"""
import threading
from typing import List

from entities.Hospital import Hospital
from entities.Patient import Patient
from entities.VitalSign import VitalSign
from entities.Ward import Ward
from services.EMRConnector import EMRConnector
from services.NotificationService import InAppChannel, NotificationService


class NotFound(Exception):
    """There is no such ward, patient or item."""


class Conflict(Exception):
    """The change can't be made as things stand, like admitting to a full ward."""


class HospitalDatabase:
    def __init__(self, connector: EMRConnector):
        self._connector = connector
        self._lock = threading.RLock()
        blob = connector.load()
        self.hospital = Hospital(
            hospital_id=blob["hospital_id"],
            name=blob["name"],
            wards={w["ward_id"]: Ward.from_dict(w) for w in blob["wards"]},
            notifications=blob.get("notifications", []),
        )
        self._notifications = NotificationService([InAppChannel(self.hospital)])
        if "notifications" not in blob:
            self._first_look()

    def patient(self, patient_id: str) -> Patient:
        patient = self.hospital.find_patient(patient_id)
        if not patient:
            raise NotFound("Patient not found")
        return patient

    def ward(self, ward_id: str) -> Ward:
        ward = self.hospital.get_ward(ward_id)
        if not ward:
            raise NotFound("Ward not found")
        return ward

    def admit(self, patient: Patient) -> None:
        with self._lock:
            ward = self.ward(patient.ward_id)
            if self.hospital.find_patient(patient.patient_id):
                raise Conflict(f"Patient {patient.patient_id} is already here")
            if not ward.admit(patient):
                raise Conflict(f"{ward.name} is full")
            self._notifications.status_changed(patient, before="")
            self._save()

    def add_vitals(self, patient_id: str, readings: List[VitalSign]) -> Patient:
        with self._lock:
            patient = self.patient(patient_id)
            before = patient.update_status()
            patient.add_vitals(readings)
            self._notifications.status_changed(patient, before)
            self._save()
            return patient

    def finish_item(self, patient_id: str, item_id: str) -> Patient:
        with self._lock:
            patient = self.patient(patient_id)
            before = patient.update_status()
            item = patient.complete_item(item_id)
            if not item:
                raise NotFound("This item is already done")
            self._notifications.item_finished(patient, item)
            self._notifications.status_changed(patient, before)
            self._save()
            return patient

    def discharge(self, patient_id: str) -> None:
        with self._lock:
            patient = self.patient(patient_id)
            if patient.update_status() != "ready_for_discharge":
                raise Conflict(f"{patient.name} isn't ready to go home yet")
            self.ward(patient.ward_id).discharge(patient_id)
            self._notifications.discharged(patient)
            self._save()

    def notifications_for(self, username: str) -> List[dict]:
        return [
            {**{k: v for k, v in n.items() if k != "read_by"}, "read": username in n["read_by"]}
            for n in self.hospital.notifications
        ]

    def mark_notifications_read(self, username: str) -> None:
        with self._lock:
            for notification in self.hospital.notifications:
                if username not in notification["read_by"]:
                    notification["read_by"].append(username)
            self._save()

    def _first_look(self) -> None:
        """On the first start, report the patients who already need attention."""
        for ward in self.hospital.list_wards():
            for patient in ward.list_patients():
                if patient.update_status() == "urgent":
                    self._notifications.status_changed(patient, before="")

    def _save(self) -> None:
        self._connector.save(self.hospital.to_record())
