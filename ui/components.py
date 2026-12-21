"""Shared, escaped presentation and portable report serialization."""

import json
from html import escape
from pathlib import Path

import streamlit as st

from models.incident import IncidentAnalysis

DEMO_MODE = "Offline demonstration (prewritten)"
LOCAL_MODE = "Local AI — Ollama (real inference)"
CLOUD_MODE = "Cloud AI — OpenAI (optional)"


def apply_styles() -> None:
    st.html(Path(__file__).with_name("styles.css"))


def step(number: int, title: str) -> None:
    st.html(f'<div class="ops-step"><span>{number}</span>{escape(title)}</div>')


def summary_card(text: str) -> None:
    # Model output is untrusted text, including HTML/Markdown and remote URLs.
    st.html(f'<div class="ops-summary">{escape(text)}</div>')


def header(mode: str, model: str, status: tuple[str, str] | None) -> None:
    st.html('<p class="ops-eyebrow">Cloud operations / Incident intelligence</p>')
    st.title("AI CloudOps Incident Assistant")
    st.html('<p class="ops-subtitle">AI-Powered Incident Analysis &amp; Troubleshooting</p>')
    provider = {DEMO_MODE: "Prewritten demonstration", LOCAL_MODE: "Local inference · Ollama", CLOUD_MODE: "Cloud inference · OpenAI"}[mode]
    label, tone = status if status else ("Local connection · not checked", "")
    friendly_model = "Gemma 4 E2B" if model == "gemma4:e2b" else model
    st.html('<div class="ops-status">'
            f'<span class="ops-pill">{escape(provider)}</span>'
            f'<span class="ops-pill">Local model · {escape(friendly_model)}</span>'
            f'<span class="ops-pill {escape(tone)}">{escape(label)}</span></div>')


def analysis_report(analysis: IncidentAnalysis, mode: str, model: str | None) -> str:
    """No raw input, environment, credentials, or model HTML is added to exports."""
    return json.dumps({
        "application": "AI CloudOps Incident Assistant",
        "mode": mode,
        "model": model,
        "prewritten": mode == DEMO_MODE,
        "notice": "Advisory only. Hypotheses are unconfirmed; confidence is uncalibrated. Human review required.",
        "analysis": analysis.model_dump(mode="json"),
    }, indent=2, ensure_ascii=False)
