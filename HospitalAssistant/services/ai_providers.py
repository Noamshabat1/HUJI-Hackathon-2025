"""
The AI models the assistant can use.

Each one turns instructions and a conversation into an answer. To add another,
write a class with `name`, `model` and `answer()`, and add it to PROVIDERS.
"""
import os
from typing import Dict, List, Optional, Protocol

import requests

Conversation = List[Dict[str, str]]  # [{"role": "user" | "assistant", "text": ...}]


class AIError(Exception):
    """The AI couldn't answer. The message is shown to the person who asked."""


class AIProvider(Protocol):
    name: str
    model: str

    def answer(self, instructions: str, conversation: Conversation) -> str:
        ...


class GeminiProvider:
    """Google's Gemini. Needs GEMINI_API_KEY."""
    name = "gemini"

    def __init__(self):
        self.model = os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"
        self._key = os.getenv("GEMINI_API_KEY", "")
        self._url = (os.getenv("GEMINI_URL") or "https://generativelanguage.googleapis.com").rstrip("/")

    def answer(self, instructions: str, conversation: Conversation) -> str:
        if not self._key:
            raise AIError("Gemini needs a key. Add GEMINI_API_KEY to the .env file and start the app again.")
        roles = {"user": "user", "assistant": "model"}
        try:
            response = requests.post(
                f"{self._url}/v1beta/models/{self.model}:generateContent",
                headers={"x-goog-api-key": self._key},
                json={
                    "systemInstruction": {"parts": [{"text": instructions}]},
                    "contents": [
                        {"role": roles[turn["role"]], "parts": [{"text": turn["text"]}]}
                        for turn in conversation
                    ],
                    "generationConfig": {"temperature": 0},
                },
                timeout=(10, 60),
            )
        except requests.RequestException as error:
            raise AIError("Can't reach Gemini. Check the internet connection and try again.") from error
        if not response.ok:
            raise AIError(f"Gemini said: {_error_message(response)}")
        candidates = response.json().get("candidates") or [{}]
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
        if not text:
            raise AIError("Gemini sent back an empty answer. Try asking in another way.")
        return text


def _error_message(response: requests.Response) -> str:
    try:
        return response.json()["error"]["message"]
    except (ValueError, KeyError, TypeError):
        return f"error {response.status_code}"


class OllamaProvider:
    """A free model that runs on your own computer, through Ollama."""
    name = "ollama"

    def __init__(self):
        self.model = os.getenv("OLLAMA_MODEL") or "gemma3:4b"
        self._url = (os.getenv("OLLAMA_URL") or "http://localhost:11434").rstrip("/")

    def answer(self, instructions: str, conversation: Conversation) -> str:
        messages = [{"role": "system", "content": instructions}]
        messages += [{"role": turn["role"], "content": turn["text"]} for turn in conversation]
        try:
            response = requests.post(
                f"{self._url}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    # Facts from a record, so no creativity, and room for a long conversation
                    "options": {"temperature": 0, "num_ctx": 8192},
                },
                timeout=(5, 300),
            )
        except requests.Timeout as error:
            raise AIError("The local model took too long to answer. Try a smaller one.") from error
        except requests.RequestException as error:
            raise AIError("Can't reach Ollama. Start it on this computer and try again.") from error
        if response.status_code == 404:
            raise AIError(f"The model {self.model} isn't downloaded yet. Run: ollama pull {self.model}")
        if not response.ok:
            raise AIError(f"Ollama answered with an error ({response.status_code}).")
        return response.json()["message"]["content"]


PROVIDERS = {provider.name: provider for provider in (GeminiProvider, OllamaProvider)}


def choose_provider() -> Optional[AIProvider]:
    """
    AI_PROVIDER picks the AI. Without it, Gemini is used when there is a key.
    None means no AI: the assistant then answers from the record alone.
    """
    choice = (os.getenv("AI_PROVIDER") or "").strip().lower()
    if not choice:
        choice = "gemini" if os.getenv("GEMINI_API_KEY") else "none"
    if choice == "none":
        return None
    if choice not in PROVIDERS:
        options = ", ".join([*PROVIDERS, "none"])
        raise ValueError(f"AI_PROVIDER is '{choice}', but it can only be one of: {options}")
    return PROVIDERS[choice]()
