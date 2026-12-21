"""Native Ollama requests use an in-memory transport; no daemon is needed."""

import json
from unittest.mock import Mock

import httpx2
import pytest

from ai.analyzer import analyze_incident
from ai.errors import InputError, ProviderError
from ai.ollama_provider import OllamaProvider
from config import OLLAMA_BASE_URL, OllamaSettings
from models.incident import IncidentAnalysis, Source


def local_metadata(**overrides):
    return {
        "details": {"format": "safetensors"},
        "capabilities": ["completion", "thinking"],
        "thinking": {"values": [False, True]},
        "model_info": {"gemma4.context_length": 131072},
        **overrides,
    }


def chat_body(content, **overrides):
    return {
        "model": "gemma4:e2b", "done": True, "done_reason": "stop",
        "message": {"role": "assistant", "content": content},
        **overrides,
    }


def mocked_provider(monkeypatch, handler, settings=None):
    real_client = httpx2.Client

    def make_client(**kwargs):
        assert kwargs["trust_env"] is False
        assert kwargs["follow_redirects"] is False
        assert kwargs["timeout"].connect == 5
        return real_client(**kwargs, transport=httpx2.MockTransport(handler))

    monkeypatch.setattr("ai.ollama_provider.httpx2.Client", make_client)
    return OllamaProvider(settings or OllamaSettings())


def test_native_schema_request_and_validation(monkeypatch, demo_case):
    requests = []
    monkeypatch.setenv("HTTP_PROXY", "http://untrusted.example:8000")
    monkeypatch.setenv("OLLAMA_HOST", "https://cloud.example")
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-be-sent")

    def handler(request):
        requests.append(request)
        assert str(request.url).startswith(OLLAMA_BASE_URL + "/api/")
        assert "authorization" not in request.headers
        body = json.loads(request.content)
        if request.url.path == "/api/show":
            assert body == {"model": "gemma4:e2b"}
            return httpx2.Response(200, json=local_metadata())
        assert request.url.path == "/api/chat"
        assert body["format"] == IncidentAnalysis.model_json_schema()
        assert body["stream"] is False
        assert body["think"] is False
        assert "tools" not in body
        assert body["options"] == {"temperature": 0, "num_predict": 3000, "num_ctx": 16384}
        assert json.loads(body["messages"][1]["content"]) == {"log": demo_case.raw_log, "source": "Database"}
        assert "must-not-be-sent" not in request.content.decode()
        return httpx2.Response(200, json=chat_body(demo_case.analysis.model_dump_json()))

    provider = mocked_provider(monkeypatch, handler)
    assert analyze_incident(demo_case.raw_log, provider, Source.DATABASE) == demo_case.analysis
    assert [request.url.path for request in requests] == ["/api/show", "/api/chat"]


@pytest.mark.parametrize("metadata,message", [
    (local_metadata(remote_host="https://ollama.com"), "cloud-backed"),
    (local_metadata(remote_model="gemma4:cloud"), "cloud-backed"),
    (local_metadata(details={"format": "remote"}), "local model weights"),
    (local_metadata(details=None), "local model weights"),
    (local_metadata(capabilities=["embedding"]), "text-generation"),
    (local_metadata(capabilities="completion"), "text-generation"),
])
def test_preflight_rejects_cloud_aliases_or_unverified_models_without_sending_log(monkeypatch, metadata, message):
    calls = []

    def handler(request):
        calls.append(request)
        assert request.url.path == "/api/show"
        assert "private log" not in request.content.decode()
        return httpx2.Response(200, json=metadata)

    provider = mocked_provider(monkeypatch, handler)
    with pytest.raises(ProviderError, match=message):
        analyze_incident("private log", provider)
    assert len(calls) == 1


@pytest.mark.parametrize("status,message", [
    (404, "could not find"), (302, "redirect"), (307, "redirect"),
    (400, "structured-output"), (422, "structured-output"), (500, "available memory"), (503, "service status"),
])
@pytest.mark.parametrize("stage", ["/api/show", "/api/chat"])
def test_errors_are_actionable_sanitized_and_not_retried(monkeypatch, status, message, stage):
    calls = []

    def handler(request):
        calls.append(request)
        if request.url.path != stage:
            return httpx2.Response(200, json=local_metadata())
        return httpx2.Response(status, headers={"location": "https://cloud.example"}, json={"error": "sensitive-log-payload"})

    provider = mocked_provider(monkeypatch, handler)
    with pytest.raises(ProviderError, match=message) as caught:
        analyze_incident("private log", provider)
    assert "sensitive-log-payload" not in str(caught.value)
    assert len(calls) == (1 if stage == "/api/show" else 2)


@pytest.mark.parametrize("exception,message", [
    (httpx2.ConnectError, "Start the Ollama app"),
    (httpx2.ReadTimeout, "timed out"),
    (httpx2.ConnectTimeout, "timed out"),
    (httpx2.ReadError, "connection failed"),
])
def test_connection_failures(monkeypatch, exception, message):
    def handler(request):
        raise exception("sensitive details", request=request)

    provider = mocked_provider(monkeypatch, handler)
    with pytest.raises(ProviderError, match=message) as caught:
        provider.analyze("private log", None)
    assert "sensitive details" not in str(caught.value)


@pytest.mark.parametrize("body,message", [
    (chat_body("not JSON"), "invalid structured"),
    (chat_body('{"summary":"missing fields"}'), "invalid structured"),
    (chat_body(""), "no analysis text"),
    (chat_body(None), "no analysis text"),
    (chat_body("{}", done=False), "incomplete"),
    (chat_body("{}", done="true"), "incomplete"),
    (chat_body("{}", done_reason="length"), "incomplete"),
    (chat_body("{}", message={"role": "user", "content": "{}"}), "unsupported response"),
    (chat_body("{}", message={"role": "assistant", "content": "{}", "tool_calls": [{"function": "run"}]}), "No tools or actions"),
    ({"error": "private raw error"}, "invalid or failed"),
    ([], "invalid or failed"),
])
def test_invalid_completions_are_never_displayed(monkeypatch, body, message):
    def handler(request):
        return httpx2.Response(200, json=local_metadata() if request.url.path == "/api/show" else body)

    provider = mocked_provider(monkeypatch, handler)
    with pytest.raises(ProviderError, match=message):
        analyze_incident("synthetic log", provider)


def test_non_json_server_response(monkeypatch):
    provider = mocked_provider(monkeypatch, lambda request: httpx2.Response(200, text="private invalid response"))
    with pytest.raises(ProviderError, match="invalid JSON"):
        provider.analyze("synthetic", None)


def test_fabricated_evidence_rejected_after_native_schema_validation(monkeypatch, demo_case):
    payload = demo_case.analysis.model_dump(mode="json")
    payload["observed_evidence"] = ["fabricated observation"]

    def handler(request):
        return httpx2.Response(200, json=local_metadata() if request.url.path == "/api/show" else chat_body(json.dumps(payload)))

    with pytest.raises(ProviderError, match="evidence not found"):
        analyze_incident(demo_case.raw_log, mocked_provider(monkeypatch, handler))


def test_long_local_input_is_not_silently_truncated(monkeypatch):
    handler = Mock(return_value=httpx2.Response(200, json=local_metadata()))
    provider = mocked_provider(monkeypatch, handler)
    with pytest.raises(InputError, match="context budget"):
        analyze_incident("x" * 20_000, provider)
    handler.assert_called_once()


def test_model_context_limit_is_respected(monkeypatch):
    handler = Mock(return_value=httpx2.Response(200, json=local_metadata(model_info={"llama.context_length": 4096})))
    with pytest.raises(InputError, match="context budget"):
        analyze_incident("short log", mocked_provider(monkeypatch, handler))
    handler.assert_called_once()


def test_separate_submissions_make_fresh_requests(monkeypatch, demo_case):
    submitted = []

    def handler(request):
        if request.url.path == "/api/show":
            return httpx2.Response(200, json=local_metadata())
        log = json.loads(json.loads(request.content)["messages"][1]["content"])["log"]
        submitted.append(log)
        payload = demo_case.analysis.model_dump(mode="json")
        payload["observed_evidence"] = [log]
        payload["summary"] = "Generated for: " + log
        return httpx2.Response(200, json=chat_body(json.dumps(payload)))

    provider = mocked_provider(monkeypatch, handler)
    first = analyze_incident("new incident A", provider)
    second = analyze_incident("different incident B", provider)
    assert first.summary != second.summary
    assert submitted == ["new incident A", "different incident B"]
