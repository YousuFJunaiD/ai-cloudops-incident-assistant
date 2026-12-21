"""Run explicitly requested live evaluations, or score saved responses offline."""

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import Field, TypeAdapter, ValidationError, model_validator

from ai.analyzer import AnalysisProvider, analyze_incident, validate_analysis, validate_input
from ai.errors import IncidentError
from ai.factory import create_live_provider
from ai.prompts import PROMPT_VERSION
from config import PROJECT_ROOT
from models.incident import IncidentAnalysis, IncidentType, NonBlank, Severity, Source, StrictModel

DATASET_PATH = PROJECT_ROOT / "evaluation/incidents.json"


class EvaluationCase(StrictModel):
    id: NonBlank
    source: Source | None
    log: NonBlank
    expected_type: IncidentType
    expected_severity: Severity


class Prediction(StrictModel):
    id: NonBlank
    analysis: IncidentAnalysis | None
    error: Literal["analysis_failed"] | None

    @model_validator(mode="after")
    def exactly_one_outcome(self) -> "Prediction":
        if (self.analysis is None) == (self.error is None):
            raise ValueError("Exactly one of analysis and error is required")
        return self


class EvaluationRun(StrictModel):
    origin: Literal["live_ollama", "live_openai"]
    model: NonBlank
    prompt_version: NonBlank
    created_at: datetime
    dataset_sha256: NonBlank
    predictions: list[Prediction] = Field(min_length=1)


def load_dataset(path: Path = DATASET_PATH) -> list[EvaluationCase]:
    cases = TypeAdapter(list[EvaluationCase]).validate_json(path.read_text())
    if not cases or len({case.id for case in cases}) != len(cases):
        raise ValueError("Dataset must contain unique incident IDs")
    for case in cases:
        validate_input(case.log)
    return cases


def dataset_digest(cases: list[EvaluationCase]) -> str:
    payload = json.dumps([case.model_dump(mode="json") for case in cases], sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def collect_predictions(
    cases: list[EvaluationCase], provider: AnalysisProvider, *, max_characters: int = 20_000
) -> list[Prediction]:
    predictions = []
    for case in cases:
        try:
            # Only the log and source reach the provider, never expected labels.
            analysis = analyze_incident(case.log, provider, case.source, max_characters=max_characters)
            predictions.append(Prediction(id=case.id, analysis=analysis, error=None))
        except IncidentError:
            # Persist a safe category, never a raw exception or provider request.
            predictions.append(Prediction(id=case.id, analysis=None, error="analysis_failed"))
    return predictions


def score_predictions(cases: list[EvaluationCase], predictions: list[Prediction]) -> dict:
    if not cases or len({case.id for case in cases}) != len(cases):
        raise ValueError("Dataset must contain unique incident IDs")
    by_id = {prediction.id: prediction for prediction in predictions}
    if len(by_id) != len(predictions) or set(by_id) != {case.id for case in cases}:
        raise ValueError("Predictions must match dataset IDs exactly, without duplicates")
    type_correct = severity_correct = valid = 0
    expected_counts: Counter[str] = Counter()
    predicted_counts: Counter[str] = Counter()
    true_positives: Counter[str] = Counter()
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    for case in cases:
        analysis = by_id[case.id].analysis
        expected = case.expected_type.value
        expected_counts[expected] += 1
        if analysis is None:
            confusion[expected]["ERROR"] += 1
            continue
        validate_analysis(analysis, case.log)
        valid += 1
        predicted = analysis.incident_type.value
        predicted_counts[predicted] += 1
        confusion[expected][predicted] += 1
        if predicted == expected:
            type_correct += 1
            true_positives[expected] += 1
        severity_correct += int(analysis.severity == case.expected_severity)

    per_class = {}
    for label in sorted(set(expected_counts) | set(predicted_counts)):
        tp = true_positives[label]
        precision = tp / predicted_counts[label] if predicted_counts[label] else 0.0
        recall = tp / expected_counts[label] if expected_counts[label] else 0.0
        per_class[label] = {
            "support": expected_counts[label],
            "precision": precision,
            "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        }
    total = len(cases)
    return {
        "total": total,
        "valid_responses": valid,
        "failed_responses": total - valid,
        "coverage": valid / total,
        "type_accuracy_all_cases": type_correct / total,
        "type_accuracy_valid_responses": type_correct / valid if valid else None,
        "severity_accuracy_all_cases": severity_correct / total,
        "severity_accuracy_valid_responses": severity_correct / valid if valid else None,
        "type_macro_f1": sum(row["f1"] for row in per_class.values()) / len(per_class),
        "per_class": per_class,
        "confusion_matrix": dict(confusion),
        "note": "Small synthetic dataset; failures count as incorrect. This does not measure root-cause correctness, remediation safety, or production readiness.",
    }


def score_run(cases: list[EvaluationCase], run: EvaluationRun) -> dict:
    if run.dataset_sha256 != dataset_digest(cases):
        raise ValueError("The dataset differs from the one used for these predictions")
    return score_predictions(cases, run.predictions)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-dataset", action="store_true", help="Validate synthetic cases offline; does not measure AI performance")
    mode.add_argument("--live", action="store_true", help="Generate fresh responses with the selected provider (Ollama by default)")
    mode.add_argument("--predictions", type=Path, help="Score a previously saved live run without network access")
    parser.add_argument("--output", type=Path, help="New JSON file for --live results; existing files are never overwritten")
    parser.add_argument("--provider", choices=["ollama", "openai"], help="Live provider; defaults to local Ollama. OpenAI is optional and billable.")
    args = parser.parse_args(argv)
    if args.live and args.output is None:
        parser.error("--live requires --output to preserve responses for offline scoring")
    if not args.live and args.output is not None:
        parser.error("--output is only used with --live")
    if not args.live and args.provider is not None:
        parser.error("--provider is only used with --live; saved runs carry their own provenance")
    try:
        cases = load_dataset()
        if args.check_dataset:
            print(f"Validated {len(cases)} synthetic cases across {len({case.expected_type for case in cases})} classifications. No LLM calls; no performance claim.")
            return 0
        if args.live:
            if args.output.exists():
                raise ValueError("Output already exists")
            provider_name = args.provider or "ollama"
            provider, settings = create_live_provider(provider_name)
            # Preflight all inputs and destination before spending API credits.
            for case in cases:
                validate_input(case.log, settings.max_log_characters)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            prompt_version = PROMPT_VERSION
            if provider_name == "ollama":
                from ai.ollama_provider import OLLAMA_PROMPT_VERSION

                prompt_version = OLLAMA_PROMPT_VERSION
            print(f"Running {len(cases)} live {provider_name} requests using {settings.model}.", file=sys.stderr)
            run = EvaluationRun(
                origin=f"live_{provider_name}", model=settings.model, prompt_version=prompt_version,
                created_at=datetime.now(timezone.utc), dataset_sha256=dataset_digest(cases),
                predictions=collect_predictions(cases, provider, max_characters=settings.max_log_characters),
            )
            with args.output.open("x") as handle:
                handle.write(run.model_dump_json(indent=2) + "\n")
        else:
            run = EvaluationRun.model_validate_json(args.predictions.read_text())
        report = score_run(cases, run)
        print(json.dumps({"origin": run.origin, "model": run.model, "prompt_version": run.prompt_version, **report}, indent=2))
        return 0 if report["failed_responses"] == 0 else 1
    except IncidentError as exc:
        print(str(exc), file=sys.stderr)
    except (OSError, ValueError, ValidationError):
        print("Evaluation failed: check file permissions, JSON schema, unique matching IDs, dataset fingerprint, and a new output filename.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
