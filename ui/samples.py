"""Synthetic inputs only. These are never paired with answers for live inference."""

from pathlib import Path

from models.incident import Source

SAMPLE_ROOT = Path(__file__).resolve().parents[1] / "sample_logs"
SAMPLES = {
    "Payment API 503 Timeout": ("payment_api_503.txt", Source.APPLICATION),
    "PostgreSQL Connection Timeout": ("database_error.txt", Source.DATABASE),
}


def sample_input(title: str) -> tuple[str, Source]:
    filename, source = SAMPLES[title]
    return (SAMPLE_ROOT / filename).read_text(encoding="utf-8").strip(), source
