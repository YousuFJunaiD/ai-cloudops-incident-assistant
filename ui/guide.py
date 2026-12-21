"""Static product guidance, kept separate from inference and session state."""

import sys

import streamlit as st


SECTIONS = ["Analyze Incident", "How It Works", "About the Project", "Model and Provider Information", "Help / Troubleshooting"]


def render_guide(section: str) -> None:
    if section == "How It Works":
        st.subheader("Demo Guide · from log to investigation")
        st.write("Start in Analyze Incident, load Payment API 503 Timeout, then click Analyze Incident. Loading a sample only fills the editor; Ollama generates a fresh answer when you submit it.")
        st.html('''<div class="ops-flow">
          <div><b>01 / Provide a log</b>Paste a sanitized application or server log.</div>
          <div><b>02 / Choose a provider</b>Select local Ollama or explicitly opt into OpenAI.</div>
          <div><b>03 / Generate locally</b>Ollama runs Gemma on this computer in local mode.</div>
          <div><b>04 / Structure the response</b>The model generates JSON using the incident schema.</div>
          <div><b>05 / Validate and display</b>Check the schema and exact evidence excerpts.</div>
          <div><b>06 / Human review</b>An engineer evaluates hypotheses and actions.</div>
        </div>''')
        st.info("Architecture: Streamlit → shared analyzer → selected provider → schema + evidence validation → dashboard → human review.")
        st.warning("Offline demonstration follows a separate path: a fixed synthetic example → a prewritten, validated analysis. It makes no AI request.")
        st.markdown("**Presentation checklist**\n\n1. Check the local connection in the sidebar.\n2. Load the payment sample and explain its timeout evidence.\n3. Generate an analysis and distinguish evidence from hypotheses.\n4. Show missing information and action risk labels.\n5. Download the report if needed; no remediation is executed.")
    elif section == "About the Project":
        st.subheader("A focused assistant for incident investigation")
        st.write("This college project uses generative AI to turn a log excerpt into an understandable investigation starting point. Its reusable Python analyzer validates structured results before presentation.")
        st.info("Implemented: local and optional cloud inference, prewritten demos, evidence validation, advisory actions, and an evaluation dataset. There is no monitoring service, incident database, or automatic remediation.")
        st.write("Results remain in the current Streamlit session. A browser refresh or server restart may clear them. A valid schema does not establish that a diagnosis is correct.")
    elif section == "Model and Provider Information":
        st.subheader("Three explicit analysis paths")
        st.markdown("| Mode | Where it runs | What produces the result |\n|---|---|---|\n| Offline demonstration | This application | Manually prewritten examples |\n| Local AI · Ollama | This computer, 127.0.0.1:11434 | Fresh inference; default Gemma 4 E2B |\n| Cloud AI · OpenAI | OpenAI API | Fresh inference; API credentials and credits required |")
        st.write("Ollama receives the existing Pydantic JSON schema through its native structured-output API. Every completed response is validated again, including exact evidence matching. Local failures never fall back to the cloud.")
        st.caption("The sidebar connection check is a timestamped snapshot, not continuous monitoring. Model settings can be configured in this project's .env; keys are never displayed here.")
    else:
        st.subheader("Help / Troubleshooting")
        windows = sys.platform == "win32"
        language = "powershell" if windows else "bash"
        host = "127.0.0.1:11434"
        prefix = f'$env:OLLAMA_HOST = "{host}"\n' if windows else f"OLLAMA_HOST={host} "
        local_only = '$env:OLLAMA_NO_CLOUD = "1"\n' if windows else "OLLAMA_NO_CLOUD=1 "
        with st.expander("Ollama is unavailable", expanded=True):
            st.write("Open Ollama from the Windows Start menu or macOS Applications folder. You can also run the command below in a separate terminal. Check the connection again before submitting. Do not start a second server if Ollama is already running.")
            st.code(local_only + prefix + "ollama serve", language=language)
        with st.expander("The model is missing or not ready"):
            st.code(prefix + "ollama list", language=language)
            st.write("If gemma4:e2b is absent, manually download it with the command below. This requires internet and disk space; the app and launcher never download models automatically.")
            st.code(prefix + "ollama pull gemma4:e2b", language=language)
        with st.expander("Timeout, incomplete response, or invalid evidence"):
            st.write("The first load can be slower. Try a shorter log and retry. A failed response is discarded; no partial analysis or prewritten fallback is shown. README.md documents timeout, output, and context limits.")
        with st.expander("OpenAI billing / quota error"):
            st.write("Choose Local AI for fresh inference without API credits, or Offline demonstration for a prewritten example. Cloud mode needs your own valid API key and available quota.")
        st.caption("Remove credentials and personal data before pasting logs. Exported reports contain evidence excerpts: review them before sharing.")
