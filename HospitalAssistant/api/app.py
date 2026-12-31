import pathlib
from typing import List, Optional

from dotenv import load_dotenv

# Settings come from .env next to requirements.txt. Read it before anything uses it
load_dotenv(pathlib.Path(__file__).resolve().parent.parent / ".env")

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.database import Conflict, HospitalDatabase, NotFound
from core.schemas import (
    VITAL_UNITS,
    AssistantInfo,
    ChatRequest,
    ChatResponse,
    HospitalSnapshot,
    LoginRequest,
    LoginResponse,
    MonitorSchema,
    NotificationSchema,
    PatientCreate,
    PatientDetail,
    VitalSignCreate,
    WardSnapshot,
)
from entities.Patient import Patient
from entities.SocialProfile import SocialProfile
from entities.VitalSign import VitalSign
from services.AuthService import AuthService
from services.EMRConnector import get_connector
from services.LLMService import LLMService
from services.ai_providers import AIError

database = HospitalDatabase(get_connector())
auth = AuthService()
llm_service = LLMService()

app = FastAPI(title="MedAssist AI Backend")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Errors ----------
@app.exception_handler(NotFound)
def _not_found(_: Request, error: NotFound):
    return JSONResponse({"detail": str(error)}, status_code=404)


@app.exception_handler(Conflict)
def _conflict(_: Request, error: Conflict):
    return JSONResponse({"detail": str(error)}, status_code=409)


@app.exception_handler(AIError)
def _ai_error(_: Request, error: AIError):
    return JSONResponse({"detail": str(error)}, status_code=503)


# ---------- Signing in ----------
bearer = HTTPBearer(auto_error=False)


def session_token(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> str:
    if not credentials or not auth.get_user(credentials.credentials):
        raise HTTPException(401, "Please log in")
    return credentials.credentials


def current_user(token: str = Depends(session_token)) -> dict:
    return auth.get_user(token)


@app.post("/login", response_model=LoginResponse)
def login(details: LoginRequest):
    token = auth.login(details.username, details.password)
    if not token:
        raise HTTPException(401, "Invalid username or password")
    return {"token": token, "user": auth.get_user(token)}


@app.post("/logout", status_code=204)
def logout(token: str = Depends(session_token)):
    auth.logout(token)


# Everything below needs a signed-in user
router = APIRouter(dependencies=[Depends(current_user)])


# ---------- Hospital and wards ----------
@router.get("/hospital", response_model=HospitalSnapshot)
def get_hospital():
    return database.hospital.to_dict()


@router.get("/wards/{ward_id}", response_model=WardSnapshot)
def ward_status(ward_id: str):
    return database.ward(ward_id).to_dict()


# ---------- Patients ----------
@router.get("/patients/{pid}", response_model=PatientDetail)
def get_patient(pid: str):
    return database.patient(pid).to_dict()


@router.get("/patients/{pid}/monitor", response_model=Optional[MonitorSchema])
def get_monitor(pid: str):
    """The monitor's recording, or null. It is long, so the hospital's own answer leaves it out."""
    recording = database.patient(pid).monitor
    return recording.to_dict() if recording else None


@router.post("/patients", status_code=201, response_model=PatientDetail)
def add_patient(data: PatientCreate):
    details = data.model_dump(exclude={"vitals", "social_profile"})
    patient = Patient(**details, social_profile=SocialProfile(**data.social_profile.model_dump()))
    patient.add_vitals(_readings(data.vitals))
    database.admit(patient)
    return patient.to_dict()


@router.post("/patients/{pid}/vitals", response_model=PatientDetail)
def add_vitals(pid: str, vitals: List[VitalSignCreate]):
    return database.add_vitals(pid, _readings(vitals)).to_dict()


@router.post("/patients/{pid}/items/{item_id}/done", response_model=PatientDetail)
def finish_item(pid: str, item_id: str):
    return database.finish_item(pid, item_id).to_dict()


@router.delete("/patients/{pid}")
def discharge(pid: str):
    database.discharge(pid)
    return {"status": "discharged"}


def _readings(vitals: List[VitalSignCreate]) -> List[VitalSign]:
    return [
        VitalSign(
            timestamp=v.timestamp.isoformat(),
            type=v.name,
            value=v.value,
            diastolic=v.diastolic,
            unit=VITAL_UNITS[v.name],
        )
        for v in vitals
    ]


# ---------- Notifications ----------
@router.get("/notifications", response_model=List[NotificationSchema])
def notifications(user: dict = Depends(current_user)):
    return database.notifications_for(user["username"])


@router.post("/notifications/read", status_code=204)
def read_notifications(user: dict = Depends(current_user)):
    database.mark_notifications_read(user["username"])


# ---------- Assistant ----------
@router.get("/assistant", response_model=AssistantInfo)
def assistant():
    return llm_service.info()


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    history = [turn.model_dump() for turn in req.history]
    patient = database.patient(req.patientId)
    return ChatResponse(reply=llm_service.chat(patient, req.message, req.language, history))


app.include_router(router)
