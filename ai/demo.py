"""Prewritten demonstrations for fixed synthetic samples; never a live AI provider."""

import json
from dataclasses import dataclass

from ai.analyzer import validate_analysis
from ai.errors import IncidentError, InputError
from config import PROJECT_ROOT
from models.incident import IncidentAnalysis, Source


@dataclass(frozen=True)
class DemoCase:
    id: str
    title: str
    source: Source
    raw_log: str
    analysis: IncidentAnalysis


def load_demo_cases() -> dict[str, DemoCase]:
    """Read only bundled synthetic content; no .env, credentials, or network."""
    try:
        entries = json.loads((PROJECT_ROOT / "sample_logs/demo_analyses.json").read_text())
        cases = {}
        for entry in entries:
            log_path = PROJECT_ROOT / "sample_logs" / entry["log_file"]
            if log_path.resolve().parent != (PROJECT_ROOT / "sample_logs").resolve():
                raise ValueError("Invalid demo path")
            raw_log = log_path.read_text().strip()
            analysis = validate_analysis(IncidentAnalysis.model_validate(entry["analysis"]), raw_log)
            case = DemoCase(entry["id"], entry["title"], Source(entry["source"]), raw_log, analysis)
            if case.id in cases:
                raise ValueError("Duplicate demo")
            cases[case.id] = case
        if not cases:
            raise ValueError("Empty demos")
        return cases
    except (OSError, ValueError, KeyError, TypeError, IncidentError):
        raise IncidentError("Bundled demonstration data could not be loaded. Restore the sample_logs files.") from None


def demonstrate_incident(sample_id: str) -> IncidentAnalysis:
    cases = load_demo_cases()
    if sample_id not in cases:
        raise InputError("Offline mode only supports the supplied synthetic samples.")
    return cases[sample_id].analysis.model_copy(deep=True)
