import json
import os
import pathlib
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

# Tests never touch the saved hospital or a real AI, whatever .env says
os.environ["HOSPITAL_STATE_FILE"] = str(pathlib.Path(tempfile.mkdtemp()) / "state.json")
os.environ["AI_PROVIDER"] = "none"
os.environ["GEMINI_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient

import api.app as backend
from core.database import HospitalDatabase
from entities.Patient import Patient
from entities.SocialProfile import SocialProfile
from entities.VitalSign import VitalSign
from services.EMRConnector import DemoEMRConnector


@pytest.fixture
def state_file(tmp_path):
    return tmp_path / "state.json"


@pytest.fixture
def database(state_file, monkeypatch):
    fresh = HospitalDatabase(DemoEMRConnector(state_file))
    monkeypatch.setattr(backend, "database", fresh)
    return fresh


@pytest.fixture
def visitor(database):
    """Someone who isn't logged in."""
    return TestClient(backend.app)


@pytest.fixture
def client(database):
    """A logged-in doctor."""
    client = TestClient(backend.app)
    token = client.post("/login", json={"username": "doctor1", "password": "password123"}).json()["token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


@pytest.fixture
def make_patient():
    def make(readings=None, age=50, **details):
        """`readings` is a list of rounds, oldest first: [{"BP": (110, 70), "HR": 72, "SpO2": 98}]"""
        patient = Patient(
            patient_id="T-1", name="Dana Levi", age=age, ward_id="A1", preferred_language="hebrew",
            room="1A", reason="Asthma",
            social_profile=SocialProfile("family", True, "Haifa"), **details,
        )
        units = {"BP": "mmHg", "HR": "bpm", "SpO2": "%"}
        for hour, values in enumerate(readings or [{"BP": (110, 70), "HR": 72, "SpO2": 98}]):
            for kind, value in values.items():
                upper, lower = value if isinstance(value, tuple) else (value, None)
                patient.add_vitals([VitalSign(f"2026-01-01T{hour:02d}:00:00+00:00", kind, upper, units[kind], lower)])
        return patient
    return make


@pytest.fixture
def fake_ai():
    """A local web server that records what it is asked and gives a fixed answer."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            server.asked.append((self.path, json.loads(body)))
            answer = json.dumps(server.answer).encode()
            self.send_response(server.code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.asked, server.code, server.answer = [], 200, {}
    server.url = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()
