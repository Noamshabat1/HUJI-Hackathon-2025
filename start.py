"""
Starts MedAssist AI with one command:  python start.py

The first time, it also installs what the app needs, inside this folder.
Needs Python 3.10 or newer and Node.js 18 or newer. Stop it with Ctrl+C.
"""
import hashlib
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
SERVER = ROOT / "HospitalAssistant"
WEBSITE = SERVER / "med_assist_website"
VENV = SERVER / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
SERVER_PORT, WEBSITE_PORT = 8003, 3000


def stop(message: str) -> None:
    sys.exit(f"\n{message}")


def check_computer() -> None:
    if sys.version_info < (3, 10):
        stop("Python 3.10 or newer is needed. Get it at https://www.python.org/downloads")
    if not shutil.which("node") or not shutil.which("npm"):
        stop("Node.js is needed. Get it at https://nodejs.org and run this again.")
    for port in (SERVER_PORT, WEBSITE_PORT):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                stop(f"Port {port} is already in use. MedAssist may be running in another window.")


def install_once(what: str, wanted: pathlib.Path, mark: pathlib.Path, commands: list) -> None:
    """Run the commands, unless they already ran for this version of the `wanted` file."""
    version = hashlib.sha256(wanted.read_bytes()).hexdigest()
    if mark.exists() and mark.read_text() == version:
        return
    print(f"Installing what the {what} needs. This happens once and can take a few minutes.", flush=True)
    for command, folder in commands:
        if subprocess.run(command, cwd=folder).returncode != 0:
            stop(f"Installing for the {what} didn't work. The reason is in the lines above.")
    mark.write_text(version)


def wait_for_server(server: subprocess.Popen) -> None:
    for _ in range(120):
        if server.poll() is not None:
            stop("The server couldn't start. The reason is in the lines above.")
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{SERVER_PORT}/openapi.json", timeout=2)
            return
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    stop("The server is taking too long to start.")


def main() -> None:
    check_computer()
    install_once("server", SERVER / "requirements.txt", VENV / "installed.txt", [
        ([sys.executable, "-m", "venv", str(VENV)], SERVER),
        ([str(PYTHON), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", "requirements.txt"], SERVER),
    ])
    install_once("website", WEBSITE / "package-lock.json", WEBSITE / "node_modules" / "installed.txt", [
        ([shutil.which("npm"), "ci", "--no-audit", "--no-fund", "--loglevel=error"], WEBSITE),
    ])

    running = []
    try:
        server = subprocess.Popen(
            [str(PYTHON), "-m", "uvicorn", "api.app:app", "--port", str(SERVER_PORT)], cwd=SERVER)
        running.append(server)
        wait_for_server(server)
        running.append(subprocess.Popen(
            [shutil.which("node"), "node_modules/react-scripts/scripts/start.js"],
            cwd=WEBSITE, env={**os.environ, "PORT": str(WEBSITE_PORT)}))
        print(f"\nMedAssist AI opens at http://localhost:{WEBSITE_PORT}")
        print("Log in with doctor1 and password123. Press Ctrl+C here to stop.\n", flush=True)
        while all(process.poll() is None for process in running):
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        for process in running:
            if process.poll() is None:
                process.terminate()


if __name__ == "__main__":
    main()
