from unittest.mock import Mock

import pytest

from ai.analyzer import analyze_incident
from ai.errors import InputError, ProviderError
from models.incident import Source


@pytest.mark.parametrize("raw_log", ["", "   \n", None, 42, "x" * 20_001])
def test_invalid_input_never_calls_provider(raw_log):
    provider = Mock()
    with pytest.raises(InputError):
        analyze_incident(raw_log, provider)
    provider.analyze.assert_not_called()


def test_custom_limit_is_enforced():
    provider = Mock()
    with pytest.raises(InputError):
        analyze_incident("abcd", provider, max_characters=3)
    provider.analyze.assert_not_called()


def test_source_is_checked_before_provider_call():
    provider = Mock()
    with pytest.raises(InputError):
        analyze_incident("error", provider, "anything")
    provider.analyze.assert_not_called()


def test_analyzer_passes_only_clean_log_and_source(demo_case):
    provider = Mock()
    provider.analyze.return_value = demo_case.analysis
    result = analyze_incident("\n" + demo_case.raw_log + "\n", provider, Source.DATABASE)
    assert result == demo_case.analysis
    provider.analyze.assert_called_once_with(demo_case.raw_log, Source.DATABASE)


def test_invented_observation_rejected(demo_case):
    provider = Mock()
    provider.analyze.return_value = demo_case.analysis.model_copy(update={"observed_evidence": ["Database confirmed offline"]})
    with pytest.raises(ProviderError, match="evidence not found"):
        analyze_incident(demo_case.raw_log, provider)


def test_invalid_provider_result_rejected():
    provider = Mock()
    provider.analyze.return_value = {"summary": "not a validated model"}
    with pytest.raises(ProviderError, match="failed validation"):
        analyze_incident("error", provider)


def test_unvalidated_model_cannot_bypass_schema(demo_case):
    provider = Mock()
    provider.analyze.return_value = demo_case.analysis.model_copy(update={"confidence": 5.0})
    with pytest.raises(ProviderError):
        analyze_incident(demo_case.raw_log, provider)
