from pathlib import Path
from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from ai.demo import load_demo_cases
from ai.errors import ProviderError
from app import CLOUD_MODE, DEMO_MODE, LOCAL_MODE

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def start_app(mode=DEMO_MODE):
    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    assert not app.exception
    assert app.radio[0].value == LOCAL_MODE
    app.radio[0].set_value(mode).run()
    return app


@pytest.mark.parametrize("sample_id", list(load_demo_cases()))
def test_all_demos_render_without_credentials_or_network(sample_id):
    app = start_app()
    assert app.radio[0].value == DEMO_MODE
    app.selectbox(key="sample_id").select(sample_id).run()
    assert not app.text_area
    assert app.code[0].value == load_demo_cases()[sample_id].raw_log
    app.button[0].click().run()
    assert not app.exception
    assert any("OFFLINE DEMO" in item.value for item in app.warning)
    assert app.metric[0].value == load_demo_cases()[sample_id].analysis.severity.value
    assert app.metric[-1].label == "Illustrative confidence · prewritten"


def test_sample_and_mode_changes_clear_old_results():
    app = start_app()
    app.button[0].click().run()
    assert app.metric
    app.selectbox(key="sample_id").select("memory_error").run()
    assert not app.metric
    app.button[0].click().run()
    app.radio[0].set_value(CLOUD_MODE).run()
    assert not app.metric
    assert not any("OFFLINE DEMO" in item.value for item in app.warning)


def test_live_missing_key_shows_error_and_never_falls_back():
    app = start_app()
    app.radio[0].set_value(CLOUD_MODE).run()
    app.text_area(key="live_log").input("synthetic error").run()
    app.button[0].click().run()
    assert not app.exception
    assert "OPENAI_API_KEY" in app.error[0].value
    assert not app.metric


@pytest.mark.parametrize("raw_log", ["  ", "x" * 20_001])
def test_invalid_input_in_ui_does_not_request_key(raw_log):
    app = start_app()
    app.radio[0].set_value(CLOUD_MODE).run()
    app.text_area(key="live_log").input(raw_log).run()
    app.button[0].click().run()
    assert app.error
    assert "OPENAI_API_KEY" not in app.error[0].value
    assert not app.exception


def test_live_rendering_and_edits_with_fake_provider(monkeypatch, demo_case):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-fake-key")
    analyze = Mock(return_value=demo_case.analysis)
    monkeypatch.setattr("ai.provider.OpenAIProvider.analyze", analyze)
    app = start_app()
    app.radio[0].set_value(CLOUD_MODE).run()
    app.text_area(key="live_log").input(demo_case.raw_log).run()
    app.button[0].click().run()
    assert not app.exception
    assert any("CLOUD AI OUTPUT" in item.value for item in app.info)
    assert app.metric
    # Reruns do not automatically spend another request.
    app.run()
    analyze.assert_called_once()
    app.text_area(key="live_log").input("different log").run()
    assert not app.metric


def test_failed_retry_removes_previous_result(monkeypatch, demo_case):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-fake-key")
    analyze = Mock(side_effect=[demo_case.analysis, ProviderError("Safe provider failure")])
    monkeypatch.setattr("ai.provider.OpenAIProvider.analyze", analyze)
    app = start_app()
    app.radio[0].set_value(CLOUD_MODE).run()
    app.text_area(key="live_log").input(demo_case.raw_log).run()
    app.button[0].click().run()
    app.button[0].click().run()
    assert app.error[0].value == "Safe provider failure"
    assert not app.metric


def test_unexpected_errors_hide_sensitive_details(monkeypatch, demo_case):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-fake-key")
    monkeypatch.setattr("ai.provider.OpenAIProvider.analyze", Mock(side_effect=RuntimeError("secret-key-and-log")))
    app = start_app()
    app.radio[0].set_value(CLOUD_MODE).run()
    app.text_area(key="live_log").input(demo_case.raw_log).run()
    app.button[0].click().run()
    assert "secret-key-and-log" not in app.error[0].value
    assert not app.exception


def test_potentially_destructive_steps_have_explicit_review_label():
    app = start_app()
    app.selectbox(key="sample_id").select("resource_exhaustion").run()
    app.button[0].click().run()
    assert any("POTENTIALLY DESTRUCTIVE" in item.value for item in app.error)
    assert any("advisory only" in item.value for item in app.subheader)


def test_local_is_default_and_all_three_modes_are_available():
    app = start_app(LOCAL_MODE)
    assert app.radio[0].options == [DEMO_MODE, LOCAL_MODE, CLOUD_MODE]
    assert app.radio[0].value == LOCAL_MODE
    assert any("Fresh local inference" in item.value for item in app.info)
    assert not app.metric


def test_local_inference_never_uses_demo_or_cloud(monkeypatch, demo_case):
    monkeypatch.setenv("OPENAI_API_KEY", "should-not-be-used")
    cloud = Mock(side_effect=AssertionError("Cloud must not be initialized"))
    demo = Mock(side_effect=AssertionError("Demo must not be read for real inference"))
    monkeypatch.setattr("ai.provider.OpenAIProvider", cloud)
    monkeypatch.setattr("ai.demo.load_demo_cases", demo)
    local = Mock(return_value=demo_case.analysis)
    monkeypatch.setattr("ai.ollama_provider.OllamaProvider.analyze", local)
    app = start_app(LOCAL_MODE)
    app.text_area(key="live_log").input(demo_case.raw_log).run()
    app.button[0].click().run()
    assert not app.exception
    assert any("LOCAL AI OUTPUT" in item.value for item in app.info)
    assert any("gemma4:e2b" in item.value for item in app.text)
    assert app.metric
    app.run()
    local.assert_called_once()
    cloud.assert_not_called()
    demo.assert_not_called()


def test_local_failure_never_falls_back(monkeypatch):
    local = Mock(side_effect=ProviderError("Ollama is not running"))
    cloud = Mock(side_effect=AssertionError("No cloud fallback"))
    monkeypatch.setattr("ai.ollama_provider.OllamaProvider.analyze", local)
    monkeypatch.setattr("ai.provider.OpenAIProvider", cloud)
    app = start_app(LOCAL_MODE)
    app.text_area(key="live_log").input("synthetic error").run()
    app.button[0].click().run()
    assert app.error[0].value == "Ollama is not running"
    assert not app.metric
    assert not app.exception
    cloud.assert_not_called()


def test_switching_local_to_cloud_clears_result_without_sending_log(monkeypatch, demo_case):
    local = Mock(return_value=demo_case.analysis)
    cloud = Mock(side_effect=AssertionError("Mode change must not make a cloud call"))
    monkeypatch.setattr("ai.ollama_provider.OllamaProvider.analyze", local)
    monkeypatch.setattr("ai.provider.OpenAIProvider", cloud)
    app = start_app(LOCAL_MODE)
    app.text_area(key="live_log").input(demo_case.raw_log).run()
    app.button[0].click().run()
    assert app.metric
    app.radio[0].set_value(CLOUD_MODE).run()
    assert not app.metric
    assert not any("LOCAL AI OUTPUT" in item.value for item in app.info)
    cloud.assert_not_called()


def test_offline_demo_ignores_invalid_local_configuration(monkeypatch):
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "invalid")
    app = start_app()
    app.button[0].click().run()
    assert app.metric
    assert not app.exception
