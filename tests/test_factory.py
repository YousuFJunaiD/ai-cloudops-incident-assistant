from unittest.mock import Mock

import pytest

from ai.errors import ConfigurationError
from ai.factory import create_live_provider
from ai.ollama_provider import OllamaProvider
from ai.provider import OpenAIProvider


def test_default_provider_is_local_without_credentials(monkeypatch):
    cloud = Mock(side_effect=AssertionError("Cloud provider must not be initialized"))
    monkeypatch.setattr("ai.provider.OpenAIProvider", cloud)
    provider, settings = create_live_provider()
    assert isinstance(provider, OllamaProvider)
    assert settings.model == "gemma4:e2b"
    cloud.assert_not_called()


def test_cloud_requires_explicit_selection_and_credentials(monkeypatch):
    with pytest.raises(ConfigurationError, match="OPENAI_API_KEY"):
        create_live_provider("openai")
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test-key")
    provider, settings = create_live_provider("openai")
    assert isinstance(provider, OpenAIProvider)
    assert settings.model == "gpt-5.4-mini"


def test_unknown_provider_does_not_fall_back():
    with pytest.raises(ConfigurationError, match="Choose either"):
        create_live_provider("invalid")
