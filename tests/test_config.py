import pytest

from ai.errors import ConfigurationError
from config import load_ollama_settings, load_settings


def test_missing_key_has_safe_message():
    with pytest.raises(ConfigurationError, match="requires OPENAI_API_KEY"):
        load_settings()


def test_env_file_and_shell_precedence(monkeypatch, tmp_path):
    path = tmp_path / ".env"
    path.write_text("OPENAI_API_KEY=fake-file-key\nLLM_MODEL=file-model\n")
    monkeypatch.setenv("LLM_MODEL", "shell-model")
    settings = load_settings(path)
    assert settings.model == "shell-model"
    assert settings.api_key.get_secret_value() == "fake-file-key"
    assert "fake-file-key" not in repr(settings)


@pytest.mark.parametrize("name,value", [
    ("LLM_MODEL", " "), ("LLM_TIMEOUT_SECONDS", "0"), ("LLM_TIMEOUT_SECONDS", "nan"),
    ("LLM_TIMEOUT_SECONDS", "121"), ("LLM_MAX_OUTPUT_TOKENS", "9000"),
    ("MAX_LOG_CHARACTERS", "20001"), ("MAX_LOG_CHARACTERS", "oops"),
])
def test_invalid_settings_are_sanitized(monkeypatch, name, value):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-private-test-key")
    monkeypatch.setenv(name, value)
    with pytest.raises(ConfigurationError) as caught:
        load_settings()
    assert "fake-private-test-key" not in str(caught.value)
    assert "Invalid live configuration" in str(caught.value)


def test_no_parent_env_discovery(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text("OPENAI_API_KEY=parent-key\n")
    child = tmp_path / "child"
    child.mkdir()
    monkeypatch.chdir(child)
    with pytest.raises(ConfigurationError):
        load_settings(child / ".env")


def test_local_defaults_ignore_cloud_configuration(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "invalid-cloud-model")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "not-a-number")
    settings = load_ollama_settings()
    assert settings.model == "gemma4:e2b"
    assert settings.timeout_seconds == 180
    assert not hasattr(settings, "api_key")


def test_local_env_settings_and_shell_precedence(monkeypatch, tmp_path):
    path = tmp_path / ".env"
    path.write_text("OLLAMA_MODEL=gemma4:e2b\nOLLAMA_TIMEOUT_SECONDS=240\n")
    monkeypatch.setenv("OLLAMA_MODEL", "llama3:latest")
    settings = load_ollama_settings(path)
    assert settings.model == "llama3:latest"
    assert settings.timeout_seconds == 240


@pytest.mark.parametrize("name,value", [
    ("OLLAMA_MODEL", " "), ("OLLAMA_MODEL", "gemma4:cloud"),
    ("OLLAMA_MODEL", "custom:31b-cloud"), ("OLLAMA_TIMEOUT_SECONDS", "nan"),
    ("OLLAMA_TIMEOUT_SECONDS", "0"), ("OLLAMA_TIMEOUT_SECONDS", "601"),
    ("OLLAMA_MAX_OUTPUT_TOKENS", "0"), ("OLLAMA_CONTEXT_LENGTH", "2048"),
    ("MAX_LOG_CHARACTERS", "20001"),
])
def test_invalid_local_settings_are_safe(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ConfigurationError, match="Invalid Ollama configuration"):
        load_ollama_settings()
