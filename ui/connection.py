"""Explicit, log-free local readiness check; never contacts a cloud endpoint."""

from datetime import datetime

import httpx2

from ai.errors import ProviderError
from ai.ollama_provider import _check_local_model, _post_json


def check_connection(model: str) -> tuple[str, str]:
    try:
        with httpx2.Client(timeout=3, trust_env=False, follow_redirects=False) as client:
            metadata = _post_json(client, "/api/show", {"model": model})
            _check_local_model(metadata)
    except httpx2.ConnectError:
        return ("Ollama unavailable · start the Ollama app", "warning")
    except httpx2.TimeoutException:
        return ("Ollama check timed out · try again", "warning")
    except (httpx2.RequestError, ProviderError):
        return ("Model not ready · check installed models and local service", "warning")
    return (f"Local model ready · checked {datetime.now():%H:%M:%S}", "ready")
