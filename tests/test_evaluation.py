from datetime import datetime, timezone
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from ai.demo import load_demo_cases
from ai.errors import ProviderError
from evaluation.run import (
    EvaluationRun,
    Prediction,
    collect_predictions,
    dataset_digest,
    load_dataset,
    main,
    score_predictions,
    score_run,
)
from models.incident import IncidentType, Severity


def fake_analysis(case, demo_case):
    # Test fixture only, never used by the live evaluator or reported as AI performance.
    return demo_case.analysis.model_copy(update={
        "incident_type": case.expected_type,
        "severity": case.expected_severity,
        "observed_evidence": [case.log],
    })


def fake_run(cases, demo_case):
    return EvaluationRun(
        origin="live_openai", model="offline-unit-test-fake", prompt_version="test-only",
        created_at=datetime.now(timezone.utc), dataset_sha256=dataset_digest(cases),
        predictions=[Prediction(id=case.id, analysis=fake_analysis(case, demo_case), error=None) for case in cases],
    )


def test_dataset_has_ten_types_plus_unknown_and_is_separate_from_demos():
    cases = load_dataset()
    assert len(cases) >= 10
    assert {case.expected_type for case in cases} == set(IncidentType)
    assert not {case.log for case in cases} & {case.raw_log for case in load_demo_cases().values()}


def test_metrics_count_errors_in_denominator(demo_case):
    cases = load_dataset()[:3]
    wrong = fake_analysis(cases[1], demo_case).model_copy(update={"incident_type": IncidentType.DATABASE_CONNECTIVITY, "severity": Severity.CRITICAL})
    predictions = [
        Prediction(id=cases[0].id, analysis=fake_analysis(cases[0], demo_case), error=None),
        Prediction(id=cases[1].id, analysis=wrong, error=None),
        Prediction(id=cases[2].id, analysis=None, error="analysis_failed"),
    ]
    report = score_predictions(cases, predictions)
    assert report["type_accuracy_all_cases"] == pytest.approx(1 / 3)
    assert report["type_accuracy_valid_responses"] == 0.5
    assert report["severity_accuracy_all_cases"] == pytest.approx(1 / 3)
    assert report["coverage"] == pytest.approx(2 / 3)
    assert report["type_macro_f1"] == pytest.approx(2 / 9)
    assert report["confusion_matrix"]["API_TIMEOUT"]["ERROR"] == 1


def test_all_failures_are_not_reported_as_accuracy(demo_case):
    cases = load_dataset()
    predictions = [Prediction(id=case.id, analysis=None, error="analysis_failed") for case in cases]
    report = score_predictions(cases, predictions)
    assert report["type_accuracy_all_cases"] == 0
    assert report["type_accuracy_valid_responses"] is None
    assert report["type_macro_f1"] == 0


@pytest.mark.parametrize("invalid", ["duplicate", "missing", "unknown"])
def test_invalid_prediction_ids_rejected(demo_case, invalid):
    cases = load_dataset()
    predictions = fake_run(cases, demo_case).predictions
    if invalid == "duplicate":
        predictions.append(predictions[0])
    elif invalid == "missing":
        predictions.pop()
    else:
        predictions[0].id = "unknown-id"
    with pytest.raises(ValueError, match="match dataset IDs"):
        score_predictions(cases, predictions)


def test_changed_dataset_cannot_be_silently_scored(demo_case):
    cases = load_dataset()
    run = fake_run(cases, demo_case)
    cases[0].log += " changed"
    with pytest.raises(ValueError, match="dataset differs"):
        score_run(cases, run)


def test_demo_provenance_not_accepted_as_live(demo_case):
    payload = fake_run(load_dataset(), demo_case).model_dump()
    payload["origin"] = "offline_demo"
    with pytest.raises(ValidationError):
        EvaluationRun.model_validate(payload)


def test_collection_sends_no_expected_labels_and_records_failures(demo_case):
    cases = load_dataset()[:2]
    provider = Mock()
    provider.analyze.side_effect = [fake_analysis(cases[0], demo_case), ProviderError("sensitive error must not be saved")]
    predictions = collect_predictions(cases, provider)
    provider.analyze.assert_any_call(cases[0].log, cases[0].source)
    provider.analyze.assert_any_call(cases[1].log, cases[1].source)
    assert predictions[1].error == "analysis_failed"
    assert "sensitive error" not in predictions[1].model_dump_json()


def test_check_dataset_cli_requires_no_key(capsys):
    assert main(["--check-dataset"]) == 0
    assert "No LLM calls; no performance claim" in capsys.readouterr().out


def test_saved_scoring_is_offline(demo_case, tmp_path, capsys):
    path = tmp_path / "fake-test-only.json"
    path.write_text(fake_run(load_dataset(), demo_case).model_dump_json())
    assert main(["--predictions", str(path)]) == 0
    assert '"valid_responses": 12' in capsys.readouterr().out


def test_existing_output_is_not_overwritten(tmp_path):
    path = tmp_path / "existing.json"
    path.write_text("preserve this")
    assert main(["--live", "--output", str(path)]) == 1
    assert path.read_text() == "preserve this"


def test_live_mode_requires_credentials(tmp_path, capsys):
    assert main(["--live", "--provider", "openai", "--output", str(tmp_path / "new.json")]) == 1
    assert "OPENAI_API_KEY" in capsys.readouterr().err
    assert not (tmp_path / "new.json").exists()


def test_cli_must_explicitly_choose_a_mode():
    with pytest.raises(SystemExit) as caught:
        main([])
    assert caught.value.code == 2


def test_invalid_saved_file_hides_input(tmp_path, capsys):
    path = tmp_path / "bad.json"
    path.write_text('{"private-input": "should-not-appear"}')
    assert main(["--predictions", str(path)]) == 1
    assert "should-not-appear" not in capsys.readouterr().err


def test_live_collection_cli_with_fake_provider(monkeypatch, tmp_path, demo_case, capsys):
    cases = load_dataset()
    by_log = {case.log: fake_analysis(case, demo_case) for case in cases}
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test-key")
    provider = Mock()
    provider.analyze.side_effect = lambda log, source: by_log[log]
    monkeypatch.setattr("ai.provider.OpenAIProvider", lambda settings: provider)
    path = tmp_path / "test-only-results.json"
    assert main(["--live", "--provider", "openai", "--output", str(path)]) == 0
    run = EvaluationRun.model_validate_json(path.read_text())
    assert len(run.predictions) == 12
    assert provider.analyze.call_count == 12
    assert run.dataset_sha256 == dataset_digest(cases)


def test_live_evaluation_defaults_to_ollama_without_cloud_key(monkeypatch, tmp_path, demo_case):
    cases = load_dataset()
    by_log = {case.log: fake_analysis(case, demo_case) for case in cases}
    provider = Mock()
    provider.analyze.side_effect = lambda log, source: by_log[log]
    cloud = Mock(side_effect=AssertionError("No cloud inference authorized"))
    monkeypatch.setattr("ai.ollama_provider.OllamaProvider", lambda settings: provider)
    monkeypatch.setattr("ai.provider.OpenAIProvider", cloud)
    path = tmp_path / "local-test-only.json"
    assert main(["--live", "--output", str(path)]) == 0
    run = EvaluationRun.model_validate_json(path.read_text())
    assert run.origin == "live_ollama"
    assert run.model == "gemma4:e2b"
    assert run.prompt_version.endswith("ollama-v1")
    assert provider.analyze.call_count == 12
    cloud.assert_not_called()
    assert main(["--predictions", str(path)]) == 0


def test_cannot_relabel_saved_results_with_provider_flag(tmp_path):
    with pytest.raises(SystemExit):
        main(["--predictions", str(tmp_path / "run.json"), "--provider", "openai"])
