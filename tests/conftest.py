"""Block network connections and isolate real user configuration in every test."""

import socket

import pytest

import config
from ai.demo import load_demo_cases


@pytest.fixture(autouse=True)
def offline_environment(monkeypatch, tmp_path):
    def deny_network(*args, **kwargs):
        raise AssertionError("Network access is forbidden in the offline test suite")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    monkeypatch.setattr(socket.socket, "connect_ex", deny_network)
    monkeypatch.setattr(socket, "create_connection", deny_network)
    monkeypatch.setattr(socket, "getaddrinfo", deny_network)
    monkeypatch.setattr(socket.socket, "sendto", deny_network)
    for name in ["OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID", "LLM_MODEL", "LLM_TIMEOUT_SECONDS", "LLM_MAX_OUTPUT_TOKENS", "MAX_LOG_CHARACTERS", "OLLAMA_MODEL", "OLLAMA_TIMEOUT_SECONDS", "OLLAMA_MAX_OUTPUT_TOKENS", "OLLAMA_CONTEXT_LENGTH", "OLLAMA_HOST"]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)


@pytest.fixture
def demo_case():
    return load_demo_cases()["database_error"]
