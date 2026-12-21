import pytest
from pydantic import ValidationError

from models.incident import ActionRisk, IncidentAnalysis, RecommendedAction


@pytest.mark.parametrize("confidence", [-0.1, 1.1, float("nan"), float("inf"), "0.9", True])
def test_invalid_confidence(demo_case, confidence):
    payload = demo_case.analysis.model_dump()
    payload["confidence"] = confidence
    with pytest.raises(ValidationError):
        IncidentAnalysis.model_validate(payload)


@pytest.mark.parametrize("field,value", [
    ("severity", "URGENT"), ("incident_type", "invented"), ("summary", "  "),
    ("observed_evidence", []), ("observed_evidence", [" "]),
    ("possible_root_causes", []), ("missing_information", [""]),
    ("recommended_actions", []), ("unexpected", "field"),
])
def test_rejects_invalid_fields(demo_case, field, value):
    payload = demo_case.analysis.model_dump()
    payload[field] = value
    with pytest.raises(ValidationError):
        IncidentAnalysis.model_validate(payload)


@pytest.mark.parametrize("field", list(IncidentAnalysis.model_fields))
def test_every_analysis_field_is_required(demo_case, field):
    payload = demo_case.analysis.model_dump()
    del payload[field]
    with pytest.raises(ValidationError):
        IncidentAnalysis.model_validate(payload)


@pytest.mark.parametrize("confidence", [0.0, 1.0])
def test_confidence_boundary_is_valid(demo_case, confidence):
    payload = demo_case.analysis.model_dump()
    payload["confidence"] = confidence
    assert IncidentAnalysis.model_validate(payload).confidence == confidence


@pytest.mark.parametrize("description,risk", [
    ("Delete the database files", ActionRisk.POTENTIALLY_DESTRUCTIVE),
    ("Run rm on the cache directory", ActionRisk.POTENTIALLY_DESTRUCTIVE),
    ("Restart the service", ActionRisk.CHANGE_REQUIRES_REVIEW),
    ("Inspect current service metrics", ActionRisk.READ_ONLY),
])
def test_obvious_risk_is_flagged_even_if_provider_marks_read_only(description, risk):
    action = RecommendedAction(description=description, risk="READ_ONLY", rationale="Investigate the incident.")
    assert action.risk == risk


def test_provider_high_risk_is_never_downgraded():
    action = RecommendedAction(description="Perform the proposed procedure", risk="POTENTIALLY_DESTRUCTIVE", rationale="May lose data.")
    assert action.risk == ActionRisk.POTENTIALLY_DESTRUCTIVE
