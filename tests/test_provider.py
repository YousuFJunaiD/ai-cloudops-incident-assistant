"""Exercise the real SDK parser through an in-memory HTTP transport."""

import json

import httpx2
import pytest
from openai import OpenAI
from pydantic import SecretStr

from ai.analyzer import analyze_incident
from ai.errors import ProviderError
from ai.provider import OpenAIProvider
from config import Settings
from models.incident import Source


def response_body(text=None, *, status="completed", refusal=False):
    content = [{"type": "refusal", "refusal": "private refusal text"}] if refusal else [{"type": "output_text", "text": text, "annotations": []}]
    return {
        "id": "resp_offline_test", "object": "response", "created_at": 0,
        "model": "gpt-5.4-mini", "status": status,
        "output": [{"id": "msg_offline_test", "type": "message", "role": "assistant", "status": "completed", "content": content}] if text is not None or refusal else [],
        "parallel_tool_calls": False, "tool_choice": "auto", "tools": [],
    }


def provider_with_transport(monkeypatch, handler):
    def make_client(**kwargs):
        assert kwargs["base_url"] == "https://api.openai.com/v1"
        assert kwargs["max_retries"] == 0
        assert kwargs["timeout"] == 60
        return OpenAI(**kwargs, http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))

    monkeypatch.setattr("ai.provider.OpenAI", make_client)
    return OpenAIProvider(Settings(api_key=SecretStr("offline-test-key")))


def test_actual_sdk_schema_serialization_and_parsing_offline(monkeypatch, demo_case):
    requests = []

    def handler(request):
        requests.append(request)
        body = json.loads(request.content)
        assert request.url.path == "/v1/responses"
        assert body["model"] == "gpt-5.4-mini"
        assert body["store"] is False
        assert body["max_output_tokens"] == 3000
        assert "tools" not in body
        assert body["text"]["format"]["type"] == "json_schema"
        assert body["text"]["format"]["strict"] is True
        schema = body["text"]["format"]["schema"]
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == set(schema["properties"])
        assert body["input"][0]["role"] == "system"
        assert json.loads(body["input"][1]["content"]) == {"source": "Database", "log": demo_case.raw_log}
        return httpx2.Response(200, json=response_body(demo_case.analysis.model_dump_json()))

    provider = provider_with_transport(monkeypatch, handler)
    assert analyze_incident(demo_case.raw_log, provider, Source.DATABASE) == demo_case.analysis
    assert len(requests) == 1


@pytest.mark.parametrize("status,message", [(401, "credentials"), (429, "quota"), (500, "could not complete"), (400, "could not complete")])
def test_http_failures_are_sanitized_without_retries(monkeypatch, status, message):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx2.Response(status, json={"error": {"message": "secret-log-and-key", "type": "test", "code": None}})

    provider = provider_with_transport(monkeypatch, handler)
    with pytest.raises(ProviderError, match=message) as caught:
        provider.analyze("synthetic log", None)
    assert "secret-log-and-key" not in str(caught.value)
    assert len(calls) == 1


@pytest.mark.parametrize("exception,message", [(httpx2.ReadTimeout, "timed out"), (httpx2.ConnectError, "connect")])
def test_connection_failures_are_safe(monkeypatch, exception, message):
    def handler(request):
        raise exception("secret request payload", request=request)

    provider = provider_with_transport(monkeypatch, handler)
    with pytest.raises(ProviderError, match=message) as caught:
        provider.analyze("synthetic log", None)
    assert "secret request payload" not in str(caught.value)


@pytest.mark.parametrize("body,message", [
    (response_body("not json"), "invalid structured"),
    (response_body('{"summary":"incomplete schema"}'), "invalid structured"),
    (response_body(status="incomplete"), "incomplete"),
    (response_body(status="failed"), "incomplete"),
    (response_body(refusal=True), "declined"),
    (response_body(), "no structured"),
])
def test_unusable_responses_never_become_results(monkeypatch, body, message):
    provider = provider_with_transport(monkeypatch, lambda request: httpx2.Response(200, json=body))
    with pytest.raises(ProviderError, match=message):
        provider.analyze("synthetic log", None)
