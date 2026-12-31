from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from entities.VitalSign import VITAL_NAMES

# The highest value the app accepts for each reading, to catch typing mistakes
VITAL_LIMITS = {"BP": 300, "HR": 300, "RR": 100, "SpO2": 100, "Temp": 45}
VITAL_UNITS = {"BP": "mmHg", "HR": "bpm", "RR": "per min", "SpO2": "%", "Temp": "°C"}


class VitalSignSchema(BaseModel):
    name: str  # maps to VitalSign.type
    value: float
    diastolic: Optional[float] = None
    unit: str
    timestamp: str


class VitalSignCreate(BaseModel):
    name: Literal["BP", "HR", "RR", "SpO2", "Temp"]
    value: float = Field(gt=0)
    diastolic: Optional[float] = Field(default=None, gt=0)  # the lower blood-pressure number
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def value_is_possible(self):
        if self.value > VITAL_LIMITS[self.name]:
            raise ValueError(f"{VITAL_NAMES[self.name]} can't be higher than {VITAL_LIMITS[self.name]}")
        if self.name == "BP" and self.diastolic is None:
            raise ValueError("Blood pressure needs both numbers")
        if self.name != "BP" and self.diastolic is not None:
            raise ValueError("Only blood pressure has a second number")
        if self.diastolic is not None and self.diastolic >= self.value:
            raise ValueError("The first blood-pressure number has to be the higher one")
        return self


class CuffReading(BaseModel):
    minute: int  # minutes since the start of the recording
    value: int
    diastolic: int


class MonitorSchema(BaseModel):
    start: datetime
    # One number a minute, None where the sensor gave nothing
    HR: List[Optional[int]]
    RR: List[Optional[int]]
    SpO2: List[Optional[int]]
    BP: List[CuffReading]


class NormalRange(BaseModel):
    low: float
    high: float
    lower_low: Optional[float] = None  # the lower blood-pressure number
    lower_high: Optional[float] = None


class SocialProfileSchema(BaseModel):
    living_situation: str  # 'alone', 'family', 'institution'
    caregiver_available: bool
    home_address: str
    support_contacts: List[str] = []


class LoginRequest(BaseModel):
    username: str
    password: str


class UserSchema(BaseModel):
    username: str
    name: str
    title: str
    function: str


class LoginResponse(BaseModel):
    token: str
    user: UserSchema


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: str


class ChatRequest(BaseModel):
    patientId: str
    message: str = Field(min_length=1, max_length=4000)
    language: Literal["english", "hebrew"] = "english"
    history: List[ChatTurn] = Field(default=[], max_length=40)


class ChatResponse(BaseModel):
    reply: str


class AssistantInfo(BaseModel):
    provider: Literal["gemini", "ollama", "record"]
    model: Optional[str] = None


class PendingItem(BaseModel):
    item_id: str
    what: str
    role: str


class Appointment(BaseModel):
    what: str
    time: datetime


class Blocker(BaseModel):
    kind: Literal["item", "vital", "social"]
    what: str
    role: str
    item_id: Optional[str] = None  # only for kind "item"


class NotificationSchema(BaseModel):
    notification_id: str
    patient_id: str
    patient_name: str
    room: str
    role: str
    message: str
    time: datetime
    read: bool


class PatientBase(BaseModel):
    patient_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    age: int = Field(ge=0, le=130)
    ward_id: str
    preferred_language: str
    room: str
    reason: str
    assigned_staff: List[str]
    social_profile: SocialProfileSchema
    # None means "not recorded"
    conditions: Optional[List[str]] = None
    medications: Optional[List[str]] = None
    allergies: Optional[List[str]] = None


class PatientCreate(PatientBase):
    vitals: List[VitalSignCreate] = []


class PatientDetail(PatientBase):
    vitals: List[VitalSignSchema]
    pending_items: List[PendingItem]
    appointments: List[Appointment]
    blockers: List[Blocker]
    abnormal_vitals: List[str]
    worsening_vitals: List[str]
    admitted_at: datetime
    days_in_hospital: float
    status: Literal["urgent", "pending", "ready_for_discharge"]
    risk_score: float


class WardSnapshot(BaseModel):
    ward_id: str
    name: str
    capacity: int
    occupancy: int
    load_factor: float
    is_overloaded: bool
    average_risk: float
    patients: List[PatientDetail]


class HospitalSnapshot(BaseModel):
    hospital_id: str
    name: str
    total_capacity: int
    total_occupied: int
    total_free_beds: int
    utilisation: float
    average_patient_risk: float
    average_days_in_hospital: float
    normal_ranges: Dict[str, NormalRange]
    bottlenecks: List[WardSnapshot]
    wards: List[WardSnapshot]
