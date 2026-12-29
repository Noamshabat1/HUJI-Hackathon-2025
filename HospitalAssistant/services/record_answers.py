"""
Answers without any AI: finds the parts of the record the question asks about.

Each section has the words that ask for it. A question that matches none of
them gets the whole summary.
"""
from typing import Callable, Dict, List, Optional, Tuple

from entities.Patient import Patient

TEXT: Dict[str, Dict[str, str]] = {
    "english": {
        "patient": "Patient", "age": "age {age}", "reason": "Reason for the stay",
        "status": "Status", "urgent": "urgent", "pending": "not ready to go home yet",
        "ready_for_discharge": "ready to go home", "vitals": "Latest vitals",
        "abnormal": "outside the normal range", "worse": "getting worse",
        "conditions": "Conditions", "medications": "Medications", "allergies": "Allergies",
        "blockers": "Still needed before going home", "staff": "Staff",
        "contacts": "Contacts", "none": "none", "missing": "not recorded",
    },
    "hebrew": {
        "patient": "מטופל/ת", "age": "גיל {age}", "reason": "סיבת האשפוז",
        "status": "מצב", "urgent": "דחוף", "pending": "עדיין לא מוכן/ה לשחרור",
        "ready_for_discharge": "מוכן/ה לשחרור", "vitals": "מדדים אחרונים",
        "abnormal": "מחוץ לטווח התקין", "worse": "במגמת החמרה",
        "conditions": "מצבים רפואיים", "medications": "תרופות", "allergies": "אלרגיות",
        "blockers": "מה חסר לפני שחרור", "staff": "צוות מטפל",
        "contacts": "אנשי קשר", "none": "אין", "missing": "לא תועד",
    },
}


def _line(title: str, items: Optional[List[str]], text: Dict[str, str]) -> str:
    value = text["missing"] if items is None else ", ".join(items) or text["none"]
    return f"**{title}:** {value}"


def _about(p: Patient, t: Dict[str, str]) -> str:
    return "\n\n".join([
        f"**{t['patient']}:** {p.name}, {t['age'].format(age=p.age)}",
        f"**{t['reason']}:** {p.reason}",
        f"**{t['status']}:** {t[p.update_status()]}",
    ])


def _vitals(p: Patient, t: Dict[str, str]) -> str:
    worse = p.worsening_vitals()
    rows = []
    for v in p.get_current_vitals():
        notes = [] if v.is_within_normal_range() else [t["abnormal"]]
        notes += [t["worse"]] if v.type in worse else []
        rows.append(f"- {v.type}: {v.display()}" + (f" ({', '.join(notes)})" if notes else ""))
    return f"**{t['vitals']}:**\n\n" + ("\n".join(rows) or t["missing"])


Section = Callable[[Patient, Dict[str, str]], str]

# (words that ask for the section, how to write it)
SECTIONS: List[Tuple[Tuple[str, ...], Section]] = [
    (("vital", "blood pressure", "heart", "pulse", "oxygen", "spo2", "saturation", "מדדים", "דופק", "לחץ דם", "חמצן", "סטורציה"),
     _vitals),
    (("condition", "diagnos", "history", "מחלות", "אבחנ", "רקע"),
     lambda p, t: _line(t["conditions"], p.conditions, t)),
    (("medic", "drug", "pill", "תרופ"),
     lambda p, t: _line(t["medications"], p.medications, t)),
    (("allerg", "אלרג"),
     lambda p, t: _line(t["allergies"], p.allergies, t)),
    (("discharge", "go home", "going home", "waiting", "block", "need", "שחרור", "הביתה", "חסר"),
     lambda p, t: _line(t["blockers"], [f"{b['what']} ({b['role']})" for b in p.discharge_blockers()], t)),
    (("staff", "doctor", "nurse", "who is treating", "צוות", "רופא", "אחות", "מטפל"),
     lambda p, t: _line(t["staff"], p.assigned_staff, t)),
    (("contact", "family", "caregiver", "phone", "קשר", "משפחה", "טלפון"),
     lambda p, t: _line(t["contacts"], p.social_profile.support_contacts, t)),
]


def answer_from_record(patient: Patient, question: str, language: str) -> str:
    text = TEXT[language]
    asked = question.lower()
    wanted = [write for words, write in SECTIONS if any(word in asked for word in words)]
    # "Summary" questions, and ones that match nothing, get everything
    if not wanted or any(word in asked for word in ("summary", "everything", "סיכום", "הכל")):
        wanted = [_about, *(write for _, write in SECTIONS)]
    return "\n\n".join(write(patient, text) for write in wanted)
