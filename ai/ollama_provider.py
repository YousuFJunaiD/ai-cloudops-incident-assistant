"""Fresh inference through Ollama's native API, restricted to the local machine."""

import json

import httpx2
from pydantic import ValidationError

from ai.errors import InputError, ProviderError
from ai.prompts import PROMPT_VERSION, SYSTEM_PROMPT
from config import OLLAMA_BASE_URL, OllamaSettings
from models.incident import IncidentAnalysis, Source

OLLAMA_PROMPT_VERSION = f"{PROMPT_VERSION}-ollama-v1"


def _post_json(client: httpx2.Client, path: str, payload: dict) -> dict:
    response = client.post(f"{OLLAMA_BASE_URL}{path}", json=payload)
    if response.status_code == 404:
        raise ProviderError(
            "Ollama could not find the configured model. Run 'ollama list'; "
            "install gemma4:e2b with 'ollama pull gemma4:e2b', or set OLLAMA_MODEL "
            "to an installed local model."
        )
    if 300 <= response.status_code < 400:
        raise ProviderError("Ollama returned a redirect. Local mode refuses redirects to protect your logs.")
    if response.status_code in (400, 422):
        raise ProviderError(
            "Ollama rejected the structured-output request. Update Ollama and verify "
            "that the selected local model supports JSON-schema output."
        )
    if response.is_error:
        raise ProviderError("Ollama could not complete the request. Check its service status and available memory.")
    try:
        body = response.json()
    except ValueError:
        raise ProviderError("Ollama returned an invalid JSON response. No result was displayed.") from None
    if not isinstance(body, dict) or body.get("error"):
        raise ProviderError("Ollama returned an invalid or failed response. No result was displayed.")
    return body


def _check_local_model(metadata: dict) -> None:
    # A local daemon can also proxy cloud models. Check metadata before sending any log.
    if metadata.get("remote_host") or metadata.get("remote_model"):
        raise ProviderError("The selected Ollama model is cloud-backed. Local mode only permits downloaded local models.")
    details = metadata.get("details")
    if not isinstance(details, dict) or details.get("format") not in {"gguf", "safetensors"}:
        raise ProviderError("Could not verify local model weights. Select a downloaded local model with 'ollama list'.")
    capabilities = metadata.get("capabilities")
    if not isinstance(capabilities, list) or "completion" not in capabilities:
        raise ProviderError("This Ollama model does not report text-generation support. Choose a local completion model.")


class OllamaProvider:
    def __init__(self, settings: OllamaSettings) -> None:
        self.settings = settings

    def analyze(self, raw_log: str, source: Source | None) -> IncidentAnalysis:
        schema = IncidentAnalysis.model_json_schema()
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT + "\nReturn JSON matching this schema:\n" + json.dumps(schema)},
            {"role": "user", "content": json.dumps({"source": source.value if source else None, "log": raw_log})},
        ]
        try:
            # Ignore HTTP_PROXY / OLLAMA_HOST and never follow a redirect off loopback.
            with httpx2.Client(
                timeout=httpx2.Timeout(self.settings.timeout_seconds, connect=5),
                trust_env=False,
                follow_redirects=False,
            ) as client:
                metadata = _post_json(client, "/api/show", {"model": self.settings.model})
                _check_local_model(metadata)
                context_length = self.settings.context_length
                model_info = metadata.get("model_info", {})
                if isinstance(model_info, dict):
                    for key, value in model_info.items():
                        if key.endswith(".context_length") and type(value) is int and value > 0:
                            context_length = min(context_length, value)
                # UTF-8 bytes are a conservative token upper bound for these local models.
                # Reserve output and chat-template space to avoid silently truncating logs.
                input_budget = len(json.dumps(messages).encode("utf-8")) + 512
                if input_budget + self.settings.max_output_tokens > context_length:
                    raise InputError(
                        "The log exceeds the local model's context budget. Shorten the excerpt "
                        "or increase OLLAMA_CONTEXT_LENGTH within your model and memory limits."
                    )
                payload = {
                    "model": self.settings.model,
                    "messages": messages,
                    "format": schema,
                    "stream": False,
                    "options": {
                        "temperature": 0,
                        "num_predict": self.settings.max_output_tokens,
                        "num_ctx": context_length,
                    },
                }
                thinking = metadata.get("thinking")
                thinking_values = thinking.get("values") if isinstance(thinking, dict) else None
                if isinstance(thinking_values, list) and False in thinking_values:
                    payload["think"] = False
                body = _post_json(client, "/api/chat", payload)
        except httpx2.TimeoutException:
            raise ProviderError(
                "Ollama timed out. The first model load may be slow; try a shorter log "
                "or increase OLLAMA_TIMEOUT_SECONDS. No cloud fallback was attempted."
            ) from None
        except httpx2.ConnectError:
            raise ProviderError(
                "Cannot reach Ollama at http://127.0.0.1:11434. Start the Ollama app "
                "or run 'ollama serve', then try again."
            ) from None
        except httpx2.RequestError:
            raise ProviderError("The local Ollama connection failed. Check the service and try again.") from None

        if body.get("done") is not True or body.get("done_reason") != "stop":
            raise ProviderError(
                "Ollama returned an incomplete analysis. Shorten the log or increase "
                "OLLAMA_MAX_OUTPUT_TOKENS. No partial result was displayed."
            )
        message = body.get("message")
        if not isinstance(message, dict) or message.get("role") != "assistant" or message.get("tool_calls"):
            raise ProviderError("Ollama returned an unsupported response. No tools or actions were executed.")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("Ollama returned no analysis text. No result was displayed.")
        try:
            return IncidentAnalysis.model_validate_json(content)
        except ValidationError:
            raise ProviderError("Ollama returned an invalid structured analysis. No result was displayed.") from None
