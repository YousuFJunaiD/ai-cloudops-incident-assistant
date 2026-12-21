import os
import subprocess
import sys
import venv
from unittest.mock import Mock

import httpx2
import pytest

import launch_demo as launcher
from ai.errors import ProviderError


@pytest.fixture
def launcher_environment(monkeypatch):
    processes = []
    def popen(command, **kwargs):
        proc = Mock()
        proc.poll.return_value = None
        proc.wait.return_value = 0
        processes.append((command, kwargs, proc))
        return proc
    monkeypatch.setattr(launcher.subprocess, "Popen", popen)
    monkeypatch.setattr(launcher, "port_available", lambda port: True)
    monkeypatch.setattr(launcher, "ollama_executable", lambda: "/usr/local/bin/ollama")
    monkeypatch.setattr(launcher.time, "sleep", lambda _: None)
    original = httpx2.Client
    def client(**kwargs):
        return original(transport=httpx2.MockTransport(lambda request: httpx2.Response(200, json={"details": {"format": "gguf"}, "capabilities": ["completion"]})), **kwargs)
    monkeypatch.setattr(launcher.httpx2, "Client", client)
    return processes


def test_reuses_running_ollama_and_skips_occupied_streamlit_port(monkeypatch, launcher_environment):
    monkeypatch.setattr(launcher, "server_ready", lambda: True)
    monkeypatch.setattr(launcher, "port_available", lambda port: port == 8503)
    assert launcher.main() == 0
    assert len(launcher_environment) == 1
    command, kwargs, proc = launcher_environment[0]
    assert "streamlit" in command
    assert command[command.index("--server.port") + 1] == "8503"
    assert command[command.index("--server.address") + 1] == "127.0.0.1"
    assert kwargs["cwd"] == launcher.PROJECT


def test_starts_only_missing_local_server_and_cleans_up_owned_processes(monkeypatch, launcher_environment):
    monkeypatch.setattr(launcher, "server_ready", Mock(side_effect=[False, True]))
    assert launcher.main() == 0
    command, kwargs, proc = launcher_environment[0]
    assert command == ["/usr/local/bin/ollama", "serve"]
    assert kwargs["env"]["OLLAMA_HOST"] == "127.0.0.1:11434"
    assert kwargs["env"]["OLLAMA_NO_CLOUD"] == "1"
    proc.terminate.assert_called_once()
    assert len(launcher_environment) == 2


def test_busy_ollama_port_does_not_start_second_server(monkeypatch, launcher_environment, capsys):
    monkeypatch.setattr(launcher, "server_ready", Mock(side_effect=launcher.LaunchError("Port 11434 is occupied")))
    assert launcher.main() == 1
    assert not launcher_environment
    assert "occupied" in capsys.readouterr().err


def test_missing_model_never_downloads_or_launches_streamlit(monkeypatch, launcher_environment, capsys):
    monkeypatch.setattr(launcher, "server_ready", lambda: True)
    monkeypatch.setattr(launcher, "_post_json", Mock(side_effect=ProviderError("Model missing. Run ollama list.")))
    assert launcher.main() == 1
    assert not launcher_environment
    assert "Model missing" in capsys.readouterr().err


def test_missing_venv_is_helpful(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(launcher, "PROJECT", tmp_path)
    assert launcher.main() == 1
    assert "virtual environment" in capsys.readouterr().err


def test_startup_timeout_cleans_up_only_owned_ollama(monkeypatch, launcher_environment, capsys):
    monkeypatch.setattr(launcher, "server_ready", lambda: False)
    assert launcher.main() == 1
    assert len(launcher_environment) == 1
    launcher_environment[0][2].terminate.assert_called_once()
    assert "15 seconds" in capsys.readouterr().err


@pytest.mark.parametrize("occupied", [False, True])
def test_invalid_health_response_is_not_assumed_ready(monkeypatch, occupied):
    original = httpx2.Client
    def client(**kwargs):
        assert kwargs["trust_env"] is False
        assert kwargs["follow_redirects"] is False
        def handler(request):
            assert str(request.url) == "http://127.0.0.1:11434/api/version"
            return httpx2.Response(302, headers={"Location": "https://example.test"})
        return original(transport=httpx2.MockTransport(handler), **kwargs)
    monkeypatch.setattr(launcher.httpx2, "Client", client)
    monkeypatch.setattr(launcher, "port_available", lambda _: not occupied)
    if occupied:
        with pytest.raises(launcher.LaunchError):
            launcher.server_ready()
    else:
        assert launcher.server_ready() is False


def test_windows_launch_uses_project_python_in_folder_with_spaces(monkeypatch, tmp_path, launcher_environment):
    project = tmp_path / "AI CloudOps"
    python = project / ".venv" / "Scripts" / "python.exe"
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.setattr(launcher, "PROJECT", project)
    monkeypatch.setattr(launcher, "WINDOWS", True)
    monkeypatch.setattr(launcher, "server_ready", lambda: True)
    assert launcher.main() == 0
    command, options, _ = launcher_environment[0]
    assert command[:5] == [str(python), "-m", "streamlit", "run", str(project / "app.py")]
    assert options["cwd"] == project
    assert command[command.index("--server.headless") + 1] == "false"


def test_windows_discovers_ollama_in_default_location_and_path(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher, "WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    standard = tmp_path / "Programs" / "Ollama" / "ollama.exe"
    custom = tmp_path / "Other Tools" / "ollama.exe"
    monkeypatch.setenv("PATH", os.pathsep.join([".", str(custom.parent)]))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ollama.exe").touch()
    with pytest.raises(launcher.LaunchError, match="Start menu"):
        launcher.ollama_executable()
    for exe in (custom, standard):
        exe.parent.mkdir(parents=True)
        exe.touch()
        assert launcher.ollama_executable() == str(exe)


@pytest.mark.skipif(sys.platform != "win32", reason="Requires Windows cmd.exe")
def test_double_click_entry_point_from_another_directory(tmp_path):
    # Use a real Windows interpreter with harmless stand-ins for both scripts.
    project = tmp_path / "Demo Project"
    project.mkdir()
    (project / "run_demo.bat").write_bytes((launcher.PROJECT / "run_demo.bat").read_bytes())
    for name in ("startup_check", "launch_demo"):
        (project / f"{name}.py").write_text(
            "from pathlib import Path\n"
            "assert Path.cwd() == Path(__file__).parent\n"
            f"print('ran {name}')\n"
        )

    def run_batch():
        return subprocess.run(
            r'cmd.exe /d /c ""Demo Project\run_demo.bat""',
            cwd=tmp_path, input=b"\r\n", capture_output=True, timeout=15,
        )

    missing = run_batch()
    assert missing.returncode == 1
    assert b"py -3.11 -m venv" in missing.stdout
    venv.create(project / ".venv", with_pip=False)
    success = run_batch()
    assert success.returncode == 0
    assert success.stdout.index(b"ran startup_check") < success.stdout.index(b"ran launch_demo")
