"""
LLMService

Answers questions about one patient, from that patient's record only.
Every question is sent on its own with the record and this conversation, so
nothing from one patient can reach the answer about another.

The patient's name, address, contacts and staff names are not sent to the AI.
"""
import re
from typing import Dict, List, Optional

from entities.Patient import Patient
from services.ai_providers import AIProvider, Conversation, choose_provider
from services.record_answers import answer_from_record, facts_behind

# Between the AI's answer and the record's own lines, which can hold names
FACTS_LINE = "\n\n---\n\n"

# With the other words people use for them, so the AI finds what it is asked about
VITAL_NAMES = {
    "BP": "Blood pressure", "HR": "Heart rate (pulse)", "RR": "Breathing rate (respiratory rate)",
    "SpO2": "Oxygen saturation (SpO2)", "Temp": "Temperature",
}

INSTRUCTIONS = """You help hospital staff read one patient's record.
Answer only from the record below. If the record doesn't hold the answer, say so.
Never invent a value, and don't decide on treatment: that is for the doctor.
Keep it short and clear. Answer in {language}.

RECORD
{record}"""


class LLMService:
    def __init__(self, provider: Optional[AIProvider] = None):
        self.provider = provider or choose_provider()

    def info(self) -> Dict[str, Optional[str]]:
        if self.provider is None:
            return {"provider": "record", "model": None}
        return {"provider": self.provider.name, "model": self.provider.model}

    def chat(self, patient: Patient, message: str, language: str, history: Conversation) -> str:
        if self.provider is None:
            return answer_from_record(patient, message, language)

        instructions = INSTRUCTIONS.format(language=language.capitalize(), record=describe(patient))
        conversation = [
            {"role": turn["role"], "text": hide_name(turn["text"].split(FACTS_LINE)[0], patient.name)}
            for turn in [*history, {"role": "user", "text": message}]
        ]
        answer = self.provider.answer(instructions, conversation)
        # An AI can get a number wrong, so the real ones always stand next to it
        facts = facts_behind(patient, message, language)
        return answer + FACTS_LINE + facts if facts else answer


def hide_name(text: str, name: str) -> str:
    """Replace the patient's name, whole or in part, as it is written in the record."""
    for part in [name, *name.split()]:
        text = re.sub(rf"\b{re.escape(part)}\b", "the patient", text, flags=re.IGNORECASE)
    return text


def describe(patient: Patient) -> str:
    """The record as plain text, without anything that says who the patient is."""

    def listed(items: Optional[List[str]]) -> str:
        if items is None:
            return "unknown, nobody recorded this"
        return ", ".join(items) or "none"

    vitals = [
        f"- {VITAL_NAMES.get(v.type, v.type)}: {v.display()}{'' if v.is_within_normal_range() else ' (outside the normal range)'}"
        for v in patient.get_current_vitals()
    ]
    worse = [VITAL_NAMES.get(kind, kind) for kind in patient.worsening_vitals()]
    earlier = [
        f"- {VITAL_NAMES.get(kind, kind)}: " + ", ".join(v.display() for v in sorted(patient.vitals, key=lambda v: v.taken_at()) if v.type == kind)
        for kind in dict.fromkeys(v.type for v in patient.vitals)
    ]
    lines = [
        f"Age: {patient.age}",
        f"Reason for the stay: {patient.reason}",
        f"Days in hospital: {patient.days_in_hospital():g}",
        f"Status: {patient.update_status().replace('_', ' ')}",
        f"Getting worse: {listed(worse)}",
        f"Conditions: {listed(patient.conditions)}",
        f"Medications: {listed(patient.medications)}",
        f"Allergies: {listed(patient.allergies)}",
        f"Lives: {patient.social_profile.living_situation}",
        f"Caregiver at home: {'yes' if patient.social_profile.caregiver_available else 'no'}",
        "Still needed before going home: "
        + listed([f"{b['what']} ({b['role']})" for b in patient.discharge_blockers()]),
        "Appointments: " + listed([f"{a['what']} at {a['time'][:16].replace('T', ' ')} UTC" for a in patient.appointments]),
        "Latest vitals:",
        *(vitals or ["- none recorded"]),
        "All readings, oldest first:",
        *(earlier or ["- none recorded"]),
    ]
    return "\n".join(lines)
