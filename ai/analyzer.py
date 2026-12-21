"""Provider-independent input and output validation."""

from typing import Protocol

from pydantic import ValidationError

from ai.errors import InputError, ProviderError
from config import MAX_LOG_CHARACTERS
from models.incident import IncidentAnalysis, Source


class AnalysisProvider(Protocol):
    def analyze(self, raw_log: str, source: Source | None) -> IncidentAnalysis:
        """Return an analysis or raise a safe IncidentError."""
        ...


def validate_input(raw_log: str, max_characters: int = MAX_LOG_CHARACTERS) -> str:
    if not isinstance(raw_log, str) or not raw_log.strip():
        raise InputError("Paste a non-empty log before analyzing.")
    if len(raw_log) > max_characters:
        raise InputError(f"Log exceeds the {max_characters:,}-character limit. Submit a shorter excerpt.")
    return raw_log.strip()


def validate_analysis(analysis: IncidentAnalysis, raw_log: str) -> IncidentAnalysis:
    try:
        # Revalidate even an already-created model at the provider boundary.
        validated = IncidentAnalysis.model_validate(analysis.model_dump())
    except (ValidationError, AttributeError, TypeError):
        raise ProviderError("The analysis failed validation. No result was displayed.") from None
    if any(quote not in raw_log for quote in validated.observed_evidence):
        raise ProviderError("The analysis contained evidence not found in the log. No result was displayed.")
    return validated


def analyze_incident(
    raw_log: str,
    provider: AnalysisProvider,
    source: Source | None = None,
    *,
    max_characters: int = MAX_LOG_CHARACTERS,
) -> IncidentAnalysis:
    clean_log = validate_input(raw_log, max_characters)
    if source is not None and not isinstance(source, Source):
        raise InputError("Choose a supported source or leave it unspecified.")
    return validate_analysis(provider.analyze(clean_log, source), clean_log)
