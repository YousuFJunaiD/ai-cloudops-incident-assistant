import pytest

from ai.demo import demonstrate_incident, load_demo_cases
from ai.errors import InputError
from models.incident import ActionRisk


@pytest.mark.parametrize("sample_id", list(load_demo_cases()))
def test_every_pre_written_demo_is_valid_offline(sample_id):
    case = load_demo_cases()[sample_id]
    analysis = demonstrate_incident(sample_id)
    assert analysis == case.analysis
    assert all(quote in case.raw_log for quote in analysis.observed_evidence)
    assert analysis.possible_root_causes and analysis.missing_information


def test_demo_rejects_unknown_input():
    with pytest.raises(InputError, match="only supports"):
        demonstrate_incident("arbitrary user input")


def test_demo_results_are_independent():
    analysis = demonstrate_incident("database_error")
    analysis.summary = "modified"
    assert demonstrate_incident("database_error").summary != "modified"


def test_demo_has_destructive_review_example():
    analysis = demonstrate_incident("resource_exhaustion")
    assert any(action.risk == ActionRisk.POTENTIALLY_DESTRUCTIVE for action in analysis.recommended_actions)
