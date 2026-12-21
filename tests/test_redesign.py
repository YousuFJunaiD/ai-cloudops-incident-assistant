import json
from unittest.mock import Mock

import httpx2
import pytest

from ai.errors import ProviderError
from app import LOCAL_MODE
from models.incident import ActionRisk, RecommendedAction
from tests.test_app import start_app
from ui.components import DEMO_MODE, analysis_report, summary_card
from ui.connection import check_connection
from ui.samples import SAMPLES, sample_input


@pytest.mark.parametrize("sample", list(SAMPLES))
def test_sample_only_fills_editor_and_does_not_generate(monkeypatch, sample):
    provider = Mock(side_effect=AssertionError("Loading a sample must not generate"))
    monkeypatch.setattr("ai.ollama_provider.OllamaProvider.analyze", provider)
    app = start_app(LOCAL_MODE)
    app.button(key=f"load_sample_{list(SAMPLES).index(sample)}").click().run()
    log, source = sample_input(sample)
    assert app.text_area(key="live_log").value == log
    assert app.selectbox(key="source").value == source.value
    assert not app.metric
    assert not app.exception
    provider.assert_not_called()


def test_reset_and_clear_input_have_distinct_behaviors(monkeypatch, demo_case):
    local = Mock(return_value=demo_case.analysis)
    monkeypatch.setattr("ai.ollama_provider.OllamaProvider.analyze", local)
    app = start_app(LOCAL_MODE)
    app.text_area(key="live_log").input(demo_case.raw_log).run()
    app.button(key="analyze").click().run()
    app.button(key="reset_analysis").click().run()
    assert not app.metric
    assert app.text_area(key="live_log").value == demo_case.raw_log
    app.button(key="clear_input").click().run()
    assert app.text_area(key="live_log").value == ""
    assert app.selectbox(key="source").value == "Unspecified"
    local.assert_called_once()


def test_navigation_preserves_editor_and_results_without_reanalysis(monkeypatch, demo_case):
    local = Mock(return_value=demo_case.analysis)
    monkeypatch.setattr("ai.ollama_provider.OllamaProvider.analyze", local)
    app = start_app(LOCAL_MODE)
    app.text_area(key="live_log").input(demo_case.raw_log).run()
    app.button(key="analyze").click().run()
    for section in ["How It Works", "About the Project", "Model and Provider Information", "Help / Troubleshooting"]:
        app.selectbox(key="section").select(section).run()
        assert not app.exception
    app.selectbox(key="section").select("Analyze Incident").run()
    assert app.metric
    assert app.text_area(key="live_log").value == demo_case.raw_log
    assert app.radio[0].value == LOCAL_MODE
    local.assert_called_once()


def test_connection_check_is_explicit_and_retains_results(monkeypatch, demo_case):
    check = Mock(return_value=("Local model ready · checked 10:00:00", "ready"))
    monkeypatch.setattr("ui.connection.check_connection", check)
    app = start_app()
    check.assert_not_called()
    app.button(key="analyze").click().run()
    app.button(key="check_connection").click().run()
    assert app.metric
    check.assert_called_once_with("gemma4:e2b")
    assert not app.exception


@pytest.mark.parametrize("mode,prewritten", [(DEMO_MODE, True), (LOCAL_MODE, False)])
def test_report_preserves_all_fields_and_provenance(demo_case, mode, prewritten):
    body = json.loads(analysis_report(demo_case.analysis, mode, None if prewritten else "gemma4:e2b"))
    assert body["prewritten"] is prewritten
    assert body["analysis"] == demo_case.analysis.model_dump(mode="json")
    assert "raw_log" not in body
    assert "Human review" in body["notice"]


def test_model_summary_cannot_inject_html(monkeypatch):
    html = Mock()
    monkeypatch.setattr("ui.components.st.html", html)
    summary_card('<img src="https://example.test/leak"> & <script>alert(1)</script>')
    rendered = html.call_args.args[0]
    assert "<img" not in rendered
    assert "<script" not in rendered
    assert "&lt;img" in rendered


@pytest.mark.parametrize("description", [
    "Review recent configuration changes",
    "Inspect service restart history",
    "Check the drop rate in existing metrics",
    "Review the previous database update",
    "Read delete logs for the failed request",
])
def test_read_only_history_is_not_a_change(description):
    action = RecommendedAction(description=description, risk="READ_ONLY", rationale="This evidence may inform a later change.")
    assert action.risk == ActionRisk.READ_ONLY


@pytest.mark.parametrize("description,risk", [
    ("Review recent changes and restart the service", ActionRisk.CHANGE_REQUIRES_REVIEW),
    ("Inspect restart history then delete stale files", ActionRisk.POTENTIALLY_DESTRUCTIVE),
    ("Review logs; update the configuration", ActionRisk.CHANGE_REQUIRES_REVIEW),
])
def test_mixed_investigation_and_change_still_escalates(description, risk):
    assert RecommendedAction(description=description, risk="READ_ONLY", rationale="Review carefully.").risk == risk


def mock_connection(monkeypatch, handler):
    original = httpx2.Client
    seen = []
    def factory(**kwargs):
        seen.append(kwargs)
        return original(transport=httpx2.MockTransport(handler), **kwargs)
    monkeypatch.setattr("ui.connection.httpx2.Client", factory)
    return seen


def test_ready_check_is_loopback_only_no_log_or_key(monkeypatch):
    def handler(request):
        assert str(request.url) == "http://127.0.0.1:11434/api/show"
        assert json.loads(request.content) == {"model": "gemma4:e2b"}
        assert "authorization" not in request.headers
        return httpx2.Response(200, json={"details": {"format": "safetensors"}, "capabilities": ["completion"]})
    seen = mock_connection(monkeypatch, handler)
    assert check_connection("gemma4:e2b")[1] == "ready"
    assert seen[0]["trust_env"] is False
    assert seen[0]["follow_redirects"] is False


@pytest.mark.parametrize("status,body", [
    (404, {"error": "private diagnostics"}),
    (302, {}),
    (200, {"remote_host": "https://cloud.example", "remote_model": "model"}),
    (200, {}),
])
def test_model_unavailable_check_is_safe(monkeypatch, status, body):
    mock_connection(monkeypatch, lambda request: httpx2.Response(status, json=body))
    message, tone = check_connection("gemma4:e2b")
    assert tone == "warning"
    assert "private diagnostics" not in message


@pytest.mark.parametrize("error,expected", [(httpx2.ConnectError, "unavailable"), (httpx2.ReadTimeout, "timed out")])
def test_server_unavailable_check_is_safe(monkeypatch, error, expected):
    def fail(request):
        raise error("private log secret")
    mock_connection(monkeypatch, fail)
    message, tone = check_connection("gemma4:e2b")
    assert expected in message
    assert "secret" not in message
    assert tone == "warning"


@pytest.mark.parametrize("message", ["Cannot reach Ollama. Start the Ollama app.", "Ollama could not find the configured model. Run 'ollama list'."])
def test_unavailable_ui_preserves_input_and_shows_no_result(monkeypatch, message):
    monkeypatch.setattr("ai.ollama_provider.OllamaProvider.analyze", Mock(side_effect=ProviderError(message)))
    app = start_app(LOCAL_MODE)
    app.button(key="load_sample_0").click().run()
    app.button(key="analyze").click().run()
    assert app.error[0].value == message
    assert app.text_area(key="live_log").value == sample_input("Payment API 503 Timeout")[0]
    assert not app.metric
    assert not app.exception


@pytest.mark.parametrize("description", [
    "Review recent deployment or configuration changes related to the payment-api.",
    "Verify the retry mechanism configuration for the payment-api.",
    "Inspect service metrics",
])
def test_clearly_observational_action_corrects_model_change_label(description):
    action = RecommendedAction(description=description, risk="CHANGE_REQUIRES_REVIEW", rationale="Adjusting configuration might help later.")
    assert action.risk == ActionRisk.READ_ONLY


@pytest.mark.parametrize("description", [
    "Check logs and reset the service",
    "Review configuration and enable public access",
    "Verify metrics by restarting the service",
    "Inspect logs; clear the cache",
    "Check status and apply the configuration",
    "Review metrics and implement fallback logic",
    "Review the procedure",
])
def test_mutating_or_destructive_provider_labels_remain(description):
    risk = "POTENTIALLY_DESTRUCTIVE" if description == "Review the procedure" else "CHANGE_REQUIRES_REVIEW"
    assert RecommendedAction(description=description, risk=risk, rationale="Human review.").risk.value == risk
