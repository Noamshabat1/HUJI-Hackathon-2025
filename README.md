# MedAssist AI

> A hospital assistant that shows which patients need attention, who can go home, and what is holding the others back.

Built in 24 hours at HUJI Hackathon 2025, with a Python FastAPI backend, a React dashboard and an AI assistant that answers questions about each patient.

**All the patients are made up.** This is a demo, not a medical device, and it doesn't give medical advice.

![Patient status page](docs/images/doctor_dashboard.jpg)

---

## 🌟 Key Features

| Feature | What it does |
| ------- | ------------ |
| 🚑 **Patient status** | Lists every patient with the urgent ones first, and updates every 15 seconds |
| 📈 **Vitals** | Shows the last 24 hours of heart rate, oxygen, blood pressure and breathing the way a bedside monitor does, and says what is high, low or getting worse. Staff can add new readings |
| 💬 **AI assistant** | Answers questions about one patient from that patient's record, in English or Hebrew. Works with Google Gemini, with a free model on your own computer, or with no AI at all |
| 🏠 **Discharge center** | Shows who is ready to go home, and for everyone else what is missing and who can help |
| 🔔 **Notifications** | Tells staff when a patient becomes urgent, becomes ready, or goes home |
| 👩‍⚕️ **Staff overview** | Shows who is looking after which patients |
| 📊 **Hospital stats** | Beds in use in each ward, average stay, and wards that are nearly full |

| Discharge center | Hospital stats |
| --- | --- |
| ![Discharge center](docs/images/discharge_center.jpg) | ![Hospital stats](docs/images/hospital_stats.jpg) |
| **Staff overview** | **Home** |
| ![Staff overview](docs/images/staff_overview.jpg) | ![Home](docs/images/landing.jpg) |

---

## 🚀 Quick Start

You need [Python 3.10 or newer](https://www.python.org/downloads) and [Node.js 18 or newer](https://nodejs.org).

```bash
git clone https://github.com/Noamshabat1/HUJI-Hackathon-2025.git
cd HUJI-Hackathon-2025
python start.py
```

The first start installs everything inside this folder, so it takes a few minutes. Then the app opens at http://localhost:3000.

Log in with one of the demo accounts:

| Username | Password |
| -------- | -------- |
| `doctor1` | `password123` |
| `nurse_john` | `securePassword` |
| `admin` | `admin` |

Everything you change is saved. To go back to the original sample patients, stop the app and delete `HospitalAssistant/data/hospital_state.json`.

### Choose the AI

Without any setup, the assistant answers straight from the patient's record. To ask in your own words, copy `HospitalAssistant/.env.example` to `HospitalAssistant/.env`, set one of these, and start the app again:

| AI | What to set | Where the data goes |
| -- | ----------- | ------------------- |
| **Ollama**, free | `AI_PROVIDER=ollama`, after installing [Ollama](https://ollama.com) and running `ollama pull gemma3:4b` | Stays on your computer |
| **Gemini** | `GEMINI_API_KEY=` and your [key from Google AI Studio](https://aistudio.google.com/apikey) | To Google |

An AI can get a fact wrong, so when a question is about something in the record, the record's own lines show under the answer.

The patient's name, address, contacts and staff names are left out of what the AI gets. The rest of the record is sent, so use Gemini with made-up patients only.

---

## 🧮 How It Decides

The rules are simple and readable, and they live in [`Patient.py`](HospitalAssistant/entities/Patient.py) and [`VitalSign.py`](HospitalAssistant/entities/VitalSign.py). There is no trained model, because that would need real patient data.

- **Urgent:** one reading is critical, one is clearly getting worse, or at least three of the four latest readings are outside the normal range.
- **Ready to go home:** the latest readings are normal, nothing is pending, and there is support at home.
- **Risk score:** 0.15 for patients over 75, 0.10 for each abnormal reading, and 0.10 when there is no support at home.

| Reading | Normal here | Critical |
| ------- | ----------- | -------- |
| Blood pressure | 101/60 to 139/89 mmHg | upper number 90 or less, or 220 or more |
| Heart rate | 51 to 100 bpm | 40 or less, or 131 or more |
| Breathing rate | 12 to 20 per min | 8 or less, or 25 or more |
| Oxygen (SpO₂) | 94% or more | 91% or less |

The limits follow the [NEWS2 early warning score](https://www.rcp.ac.uk/resources/national-early-warning-score-news-2/) used in UK hospitals, the [British Thoracic Society oxygen guideline](https://www.brit-thoracic.org.uk/clinical-resources/guidelines/emergency-oxygen) and the [American Heart Association](https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse). A few patients with lung disease get a lower oxygen target from their doctor, and the demo doesn't cover that.

### Where the vitals come from

All the readings are made up, like the patients. To make them behave like real ones, their small jumps, short spikes and gaps were matched to a real recording without a name, from the [MIMIC-III Waveform Database](https://physionet.org/content/mimic3wdb/1.0/) on PhysioNet. None of its data is in this project.

- **On a monitor:** the 14 patients who need it have a reading every minute and a blood pressure whenever the cuff measured. The line stops where a sensor came off.
- **Not on a monitor:** stable patients are checked by staff every few hours, so they have dots.
- **Alerts and answers** go by the readings staff recorded, and not by every movement on the monitor.

---

## 📐 Architecture

| Layer | Technology |
| ----- | ---------- |
| **Backend** | Python, FastAPI, Pydantic, Uvicorn |
| **Data** | A JSON file with 30 sample patients in three wards |
| **AI** | Google Gemini, or any Ollama model |
| **Frontend** | React |
| **Tests** | pytest, Jest and React Testing Library, run by GitHub Actions on Linux and Windows |

```plaintext
HUJI-Hackathon-2025
├── start.py                       # Starts everything
├── HospitalAssistant/
│   ├── api/app.py                 # The API
│   ├── core/                      # Changes to the hospital, and the API's data shapes
│   ├── entities/                  # Hospital, Ward, Patient, VitalSign, MonitorRecording, SocialProfile
│   ├── services/
│   │   ├── EMRConnector.py        # Where records come from and are saved
│   │   ├── NotificationService.py # Who hears about what
│   │   ├── LLMService.py          # The assistant
│   │   ├── ai_providers.py        # Gemini and Ollama
│   │   ├── record_answers.py      # Answers without AI
│   │   └── AuthService.py         # Logging in
│   ├── data/                      # Sample patients and demo accounts
│   ├── tests/
│   └── med_assist_website/        # The React dashboard
└── docs/
```

**Made to extend.** The hospital system, the notifications and the AI each sit behind a small interface. The hospital system is a demo that reads the sample file, and notifications show only in the app. To connect a real one, like a FHIR server or Slack, add a class next to the demo one. Nothing else has to change.

### Run the tests

```bash
cd HospitalAssistant
pip install -r requirements-dev.txt
python -m pytest

cd med_assist_website
npm install
npm test
```

---

## 🎥 The Original Demo

The hackathon version, from June 2025:

  <p align="center">
    <a href="https://youtu.be/jakP6N2kDo8" target="_blank">
      <img src="https://img.youtube.com/vi/jakP6N2kDo8/maxresdefault.jpg" alt="MedAssist AI Demo Thumbnail" width="600" />
    </a>
  </p>

---

## 👥 Team & Roles

| Name           | Role                |
| -------------- | ------------------- |
| Shay Morad | Team Lead & Backend     |
| Noam Shabat    | Backend & Full-Stack & DevOps & UX/UI | 
| Nitzan Ventura     |  Full-Stack & UX/UI    |
| Samuel Hayat  | Frontend & Full-Stack   |

*Built in 24 h at ********HUJI Hackathon 2025******** (May 29–30, Jerusalem).*

---

## Acknowledgments

Special thanks to [Professor Michael Rosenberg, MD](https://med.umn.edu/bio/michael-rosenberg) for his expert guidance and support throughout this project.

---

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
