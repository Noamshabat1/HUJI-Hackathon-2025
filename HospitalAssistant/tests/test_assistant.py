import pytest

import api.app as backend
from services.ai_providers import AIError, GeminiProvider, OllamaProvider, choose_provider
from services.LLMService import LLMService, describe, hide_name


# ---------- Without AI ----------
def test_answers_come_from_the_record(client):
    def ask(message, language="english"):
        return client.post("/chat", json={"patientId": "P-100", "message": message, "language": language}).json()["reply"]

    assert client.get("/assistant").json() == {"provider": "record", "model": None}
    assert ask("Any allergies?") == "**Allergies:** Penicillin"
    assert "168/96 mmHg" in ask("What are the vitals?")
    assert "Penicillin" not in ask("What are the vitals?")
    assert "Breathing rate: 24 per min (outside the normal range" in ask("How is the breathing?")
    assert "קצב נשימה: 24 per min" in ask("מה קצב הנשימה?", "hebrew")
    summary = ask("Give me a summary")
    assert "Liam Aharon" in summary and "Penicillin" in summary and "168/96 mmHg" in summary
    assert ask("יש אלרגיות?", "hebrew") == "**אלרגיות:** Penicillin"


def test_missing_allergies_are_never_called_none(client):
    reply = client.post("/chat", json={"patientId": "P-109", "message": "allergies"}).json()["reply"]
    assert reply == "**Allergies:** not recorded"


def test_chat_needs_a_known_patient_and_a_question(client):
    assert client.post("/chat", json={"patientId": "nope", "message": "hi"}).status_code == 404
    assert client.post("/chat", json={"patientId": "P-100", "message": ""}).status_code == 422


# ---------- With AI ----------
@pytest.fixture
def ollama(fake_ai, monkeypatch):
    fake_ai.answer = {"message": {"role": "assistant", "content": "All good."}}
    monkeypatch.setenv("OLLAMA_URL", fake_ai.url)
    return OllamaProvider()


@pytest.fixture
def gemini(fake_ai, monkeypatch):
    fake_ai.answer = {"candidates": [{"content": {"role": "model", "parts": [{"text": "All good."}]}}]}
    monkeypatch.setenv("GEMINI_URL", fake_ai.url)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    return GeminiProvider()


@pytest.mark.parametrize("name", ["ollama", "gemini"])
def test_the_ai_gets_the_record_without_the_name(client, fake_ai, monkeypatch, request, name):
    monkeypatch.setattr(backend, "llm_service", LLMService(request.getfixturevalue(name)))
    response = client.post("/chat", json={
        "patientId": "P-100", "message": "How is Liam Aharon doing?", "language": "hebrew",
        "history": [{"role": "user", "text": "Is Liam ok?"}, {"role": "assistant", "text": "Aharon is urgent."}],
    })
    assert response.json() == {"reply": "All good."}
    path, body = fake_ai.asked[0]
    sent = str(body)
    assert "168/96 mmHg" in sent and "Penicillin" in sent and "Hebrew" in sent
    assert "How is the patient doing?" in sent and "the patient is urgent." in sent
    for private in ("Liam", "Aharon", "Haifa", "050-555", "P-100", "Sarah Cohen"):
        assert private not in sent
    assert ("gemini-3.8-flash" in path) if name == "gemini" else (path == "/api/chat")


def test_the_real_facts_stand_under_the_ai_answer(client, fake_ai, monkeypatch, ollama):
    monkeypatch.setattr(backend, "llm_service", LLMService(ollama))
    fake_ai.answer = {"message": {"role": "assistant", "content": "The pulse is 60."}}
    reply = client.post("/chat", json={"patientId": "P-100", "message": "מה הדופק?", "language": "hebrew"}).json()["reply"]
    assert reply.startswith("The pulse is 60.\n\n---\n\n*מתוך התיק*")
    assert "דופק: 104 bpm" in reply


def test_facts_shown_to_staff_are_not_sent_back_to_the_ai(client, fake_ai, monkeypatch, ollama):
    monkeypatch.setattr(backend, "llm_service", LLMService(ollama))
    first = client.post("/chat", json={"patientId": "P-100", "message": "Which doctor?"}).json()["reply"]
    assert "Sarah Cohen" in first
    client.post("/chat", json={"patientId": "P-100", "message": "Thanks", "history": [{"role": "assistant", "text": first}]})
    assert "Sarah Cohen" not in str(fake_ai.asked[1][1])


def test_one_patient_never_reaches_the_answer_about_another(client, fake_ai, monkeypatch, ollama):
    monkeypatch.setattr(backend, "llm_service", LLMService(ollama))
    client.post("/chat", json={"patientId": "P-100", "message": "Summary"})
    client.post("/chat", json={"patientId": "P-104", "message": "Summary"})
    second = str(fake_ai.asked[1][1])
    assert "Penicillin" not in second and "168/96" not in second
    assert "Lower back pain" in second


def test_problems_with_the_ai_are_explained(client, fake_ai, monkeypatch, ollama, gemini):
    def ask(provider):
        monkeypatch.setattr(backend, "llm_service", LLMService(provider))
        response = client.post("/chat", json={"patientId": "P-100", "message": "hi"})
        assert response.status_code == 503
        return response.json()["detail"]

    fake_ai.code, fake_ai.answer = 404, {"error": "model not found"}
    assert "ollama pull gemma3:4b" in ask(ollama)
    fake_ai.code, fake_ai.answer = 400, {"error": {"code": 400, "message": "API key not valid.", "status": "INVALID_ARGUMENT"}}
    assert ask(gemini) == "Gemini said: API key not valid."
    monkeypatch.setenv("OLLAMA_URL", "http://127.0.0.1:1")
    assert "Can't reach Ollama" in ask(OllamaProvider())
    monkeypatch.setenv("GEMINI_URL", "http://127.0.0.1:1")
    assert "Can't reach Gemini" in ask(GeminiProvider())
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert "needs a key" in ask(GeminiProvider())


# ---------- Choosing the AI ----------
@pytest.mark.parametrize("choice,key,expected", [
    ("", "", None), ("", "k", "gemini"), ("none", "k", None), ("ollama", "", "ollama"), (" Gemini ", "k", "gemini"),
])
def test_choosing_the_ai(monkeypatch, choice, key, expected):
    monkeypatch.setenv("AI_PROVIDER", choice)
    monkeypatch.setenv("GEMINI_API_KEY", key)
    provider = choose_provider()
    assert (provider.name if provider else None) == expected


def test_a_typo_in_the_choice_is_explained(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "gemni")
    with pytest.raises(ValueError, match="gemini, ollama, none"):
        choose_provider()


def test_hiding_the_name_leaves_other_words_alone(make_patient):
    assert hide_name("Is dana's levity ok, Dana Levi?", "Dana Levi") == "Is the patient's levity ok, the patient?"
    assert "Dana" not in describe(make_patient()) and "Haifa" not in describe(make_patient())
