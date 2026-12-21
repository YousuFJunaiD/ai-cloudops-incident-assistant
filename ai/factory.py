"""Explicit provider selection. There is no automatic fallback between providers."""

from typing import Literal

from ai.analyzer import AnalysisProvider
from ai.errors import ConfigurationError
from config import OllamaSettings, Settings, load_ollama_settings, load_settings

ProviderName = Literal["ollama", "openai"]


def create_live_provider(
    name: ProviderName = "ollama",
) -> tuple[AnalysisProvider, OllamaSettings | Settings]:
    if name == "ollama":
        from ai.ollama_provider import OllamaProvider

        settings = load_ollama_settings()
        return OllamaProvider(settings), settings
    if name == "openai":
        from ai.provider import OpenAIProvider

        settings = load_settings()
        return OpenAIProvider(settings), settings
    raise ConfigurationError("Choose either the local Ollama provider or the optional OpenAI provider.")
