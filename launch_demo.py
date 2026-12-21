"""Local demo bootstrap. Starts only its own processes; never installs or pulls."""

import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

import httpx2

from ai.errors import IncidentError
from ai.ollama_provider import _check_local_model, _post_json
from config import OLLAMA_BASE_URL, load_ollama_settings

PROJECT = Path(__file__).resolve().parent
WINDOWS = sys.platform == "win32"


class LaunchError(Exception):
    """Safe diagnostic without raw service responses or environment values."""


def port_available(port: int) -> bool:
    with socket.socket() as listener:
        try:
            listener.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def server_ready() -> bool:
    try:
        with httpx2.Client(timeout=2, trust_env=False, follow_redirects=False) as client:
            response = client.get(f"{OLLAMA_BASE_URL}/api/version")
            body = response.json() if response.status_code == 200 else None
            if isinstance(body, dict) and isinstance(body.get("version"), str):
                return True
    except (httpx2.RequestError, ValueError):
        pass
    if not port_available(11434):
        raise LaunchError("Port 11434 is occupied but Ollama is not responding correctly. Check the existing service; no second server was started.")
    return False


def ollama_executable() -> str:
    if WINDOWS:
        # Explorer may still have the PATH from before Ollama was installed.
        # Only search absolute directories, never an implicit current directory.
        local = os.environ.get("LOCALAPPDATA")
        folders = [Path(local) / "Programs" / "Ollama"] if local else []
        folders.extend(Path(item.strip('"')) for item in os.get_exec_path())
        for folder in folders:
            candidate = folder / "ollama.exe"
            if folder.is_absolute() and candidate.is_file():
                return str(candidate)
        raise LaunchError("Open Ollama from the Windows Start menu or install Ollama for Windows, then retry.")

    found = shutil.which("ollama")
    if found:
        return found
    # Finder's PATH can differ from a Terminal shell's PATH.
    for path in ("/usr/local/bin/ollama", "/opt/homebrew/bin/ollama", "/Applications/Ollama.app/Contents/Resources/ollama"):
        if Path(path).is_file() and os.access(path, os.X_OK):
            return path
    raise LaunchError("Ollama is not running and its executable was not found. Install/start the Ollama macOS app manually.")


def stop_owned_process(process: subprocess.Popen | None) -> None:
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main() -> int:
    owned_ollama = None
    streamlit = None
    try:
        python = PROJECT / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
        if not python.is_file():
            raise LaunchError("Missing project virtual environment. Follow README.md setup instructions first.")
        settings = load_ollama_settings()
        if not server_ready():
            print("Starting a local-only Ollama server…", flush=True)
            owned_ollama = subprocess.Popen(
                [ollama_executable(), "serve"],
                env={**os.environ, "OLLAMA_HOST": "127.0.0.1:11434", "OLLAMA_NO_CLOUD": "1"},
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            for _ in range(30):
                if owned_ollama.poll() is not None:
                    raise LaunchError("Ollama exited during startup. Open the Ollama app to inspect its status.")
                time.sleep(0.5)
                try:
                    if server_ready():
                        break
                except LaunchError:
                    # A server we just started can bind before it becomes ready.
                    continue
            else:
                raise LaunchError("Ollama did not become ready within 15 seconds. Try opening the Ollama app manually.")
        with httpx2.Client(timeout=5, trust_env=False, follow_redirects=False) as client:
            _check_local_model(_post_json(client, "/api/show", {"model": settings.model}))
        print(f"Local model verified: {settings.model}. No models downloaded.", flush=True)
        port = next((p for p in range(8501, 8511) if port_available(p)), None)
        if port is None:
            raise LaunchError("Ports 8501–8510 are busy. Stop an unused local Streamlit session and retry.")
        print(f"Opening AI CloudOps Incident Assistant at http://127.0.0.1:{port}", flush=True)
        print("Keep this window open. Press Control-C to stop this demo. Existing Ollama servers are left running.", flush=True)
        streamlit = subprocess.Popen([
            str(python), "-m", "streamlit", "run", str(PROJECT / "app.py"),
            "--server.address", "127.0.0.1", "--server.port", str(port),
            "--server.headless", "false",
        ], cwd=PROJECT)
        return streamlit.wait()
    except KeyboardInterrupt:
        return 0
    except (LaunchError, IncidentError) as exc:
        print(f"Demo startup: {exc}", file=sys.stderr)
        return 1
    except (OSError, httpx2.RequestError):
        print("Demo startup failed. Check the virtual environment, local Ollama service, and file permissions. No cloud fallback was attempted.", file=sys.stderr)
        return 1
    finally:
        stop_owned_process(streamlit)
        stop_owned_process(owned_ollama)


if __name__ == "__main__":
    raise SystemExit(main())
