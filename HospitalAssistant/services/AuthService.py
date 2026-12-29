"""
AuthService

Checks usernames and passwords, and keeps track of who is signed in.
Only password hashes are stored, in data/users.json. To add an account, run
    python -m services.AuthService
from the HospitalAssistant folder. It asks for the details and prints the entry
to add to data/users.json.
"""
import hashlib
import hmac
import json
import pathlib
import secrets
import time
from typing import Dict, Optional, Tuple

USERS_FILE = pathlib.Path(__file__).resolve().parent.parent / "data" / "users.json"
SESSION_SECONDS = 12 * 60 * 60


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1)
    return f"{salt}:{digest.hex()}"


def _password_matches(password: str, stored: str) -> bool:
    salt = stored.split(":", 1)[0]
    return hmac.compare_digest(hash_password(password, salt), stored)


class AuthService:
    def __init__(self, users_file: pathlib.Path = USERS_FILE):
        entries = json.loads(users_file.read_text(encoding="utf-8"))
        self._users = {u["username"]: u for u in entries}
        self._sessions: Dict[str, Tuple[str, float]] = {}  # token -> (username, end time)
        self._unknown_user_hash = hash_password(secrets.token_hex(8))

    def login(self, username: str, password: str) -> Optional[str]:
        """Return a new session token, or None when the details are wrong."""
        user = self._users.get(username)
        # An unknown username takes as long as a wrong password
        stored = user["password_hash"] if user else self._unknown_user_hash
        if not _password_matches(password, stored) or not user:
            return None
        token = secrets.token_urlsafe(32)
        self._sessions[token] = (username, time.time() + SESSION_SECONDS)
        return token

    def get_user(self, token: str) -> Optional[dict]:
        username, ends = self._sessions.get(token, (None, 0.0))
        if ends < time.time():
            self._sessions.pop(token, None)
            return None
        return {k: v for k, v in self._users[username].items() if k != "password_hash"}

    def logout(self, token: str) -> None:
        self._sessions.pop(token, None)


if __name__ == "__main__":
    from getpass import getpass

    entry = {key: input(f"{key}: ") for key in ("username", "name", "title", "function")}
    entry["password_hash"] = hash_password(getpass("password: "))
    print(json.dumps(entry, indent=2, ensure_ascii=False))
