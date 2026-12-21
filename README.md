# AI CloudOps Incident Assistant

A Python 3.11+ college and portfolio project for explaining application, server, database, and cloud errors. **Milestone 1.1:** Streamlit, a reusable analysis engine, Pydantic validation, real local Ollama inference, optional OpenAI analysis, and prewritten demonstrations. The redesigned dashboard adds presentation guidance, sample loading, report downloads, and launchers for Windows and macOS. No Milestone 2 functionality is included.

[Windows setup](#windows-setup) · [macOS setup](#run-on-macos) · [macOS launcher](#one-click-macos-demo)

## Three clearly separated modes

| | Offline demonstration (prewritten) | Local AI — Ollama (real inference) | Cloud AI — OpenAI (optional) |
|---|---|---|---|
| Input | One of ten fixed synthetic examples | Your sanitized log excerpt | Your sanitized log excerpt |
| Output | A manually prewritten analysis | A fresh response from a local model | A fresh OpenAI model response |
| API key | Not needed | Not needed | Required |
| Internet | Not needed after dependency installation | Not needed after model/dependency installation | Required |
| API cost | None | None; uses your computer's resources | Charged to your API account |
| Label | `OFFLINE DEMO` | `LOCAL AI OUTPUT` and model name | `CLOUD AI OUTPUT` and model name |
| Confidence | Illustrative, prewritten value | Uncalibrated model estimate | Uncalibrated model estimate |

**Local AI — Ollama is selected by default**, including for live evaluations. The default model is the installed `gemma4:e2b`. Local analysis generates new responses from your submitted log; it does not look up demo answers.

**Demo mode does not analyze arbitrary logs or demonstrate measured AI accuracy.** Its sample input is read-only. A provider failure never falls back to another provider or a demo answer. Changing mode, sample, or live input clears the previous result. Only clicking **Analyze Incident** makes an inference request; ordinary UI reruns do not. OpenAI requires explicit selection of cloud mode.

## Dashboard and presentation workflow

The wide Streamlit dashboard uses a navy/slate/teal design, labeled native controls, keyboard focus indicators, and responsive columns. The sidebar opens **Analyze Incident**, **How It Works**, **About the Project**, **Model and Provider Information**, and **Help / Troubleshooting**.

1. Keep **Local AI — Ollama** selected. Click **Check local connection** in the sidebar. The header shows a timestamped readiness snapshot; it does not pretend to monitor the server continuously.
2. Click **Payment API 503 Timeout** or **PostgreSQL Connection Timeout**. These synthetic samples only populate the editor and source. They do not generate or retrieve an answer.
3. Click **Analyze Incident** for fresh inference. A loading indicator stays visible while the app generates and validates the response.
4. Review the severity, category, provider/model, and uncalibrated confidence cards. The result tabs separate **Evidence & hypotheses**, **Investigation context**, and **Recommended actions**. All original incident fields remain available.
5. **Reset Analysis** removes the result but preserves the input. **Clear input** clears both. Ordinary reruns and sidebar navigation retain the current result without generating again; changing the input, source, sample, or mode invalidates it. A browser refresh or server restart may end the session.
6. **Download analysis report** exports JSON with the full validated analysis, provider/model, prewritten flag, and advisory notice. It includes evidence excerpts, so review it before sharing. No API key or additional raw input is included.

**How It Works** contains the six-step demo guide and architecture visual. The application does not invent incident history, monitoring metrics, or persisted records. See the [dashboard screenshots](docs/screenshots/) and [verification notes](#tests-and-manual-demonstration).

## Windows setup

After the one-time setup, **double-click `run_demo.bat` in File Explorer**. Local analysis uses Gemma on your PC. No OpenAI account, API key, or `.env` file is required.

### 1. Install the tools

Use Windows 10 22H2 or newer, including Windows 11. Install [Git for Windows](https://git-scm.com/downloads/win), [Python 3.11 for Windows](https://www.python.org/downloads/release/python-3119/) (64-bit installer with the Python launcher), and [Ollama for Windows](https://ollama.com/download/windows). Allow several GB of free space for the model in addition to the [Ollama installation](https://docs.ollama.com/windows). A dedicated GPU is optional.

Open a **new PowerShell window** and check that all three commands print a version.

```powershell
git --version
py -3.11 --version
ollama --version
```

### 2. Get the project from GitHub

Run these commands in PowerShell to clone the public repository into your user folder. No GitHub sign-in is required.

```powershell
Set-Location $HOME
git clone https://github.com/YousuFJunaiD/ai-cloudops-incident-assistant.git AI-CloudOps
Set-Location "$HOME\AI-CloudOps"
```

If you already have the project, open PowerShell in the folder containing `app.py`, `requirements-dev.txt`, and `run_demo.bat` and continue below. Keep the folder locally available, especially if you use OneDrive.

### 3. Create the Windows environment

Run these commands from the project folder. Each computer needs its own virtual environment. Using the interpreter directly avoids activation and PowerShell execution policy changes.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

The test suite runs offline. For a prewritten demonstration without Ollama, skip the model setup and use the manual launch below.

### 4. Download Gemma once

Open **Ollama** from the Start menu. In PowerShell, check that the local service returns a version, then download [Gemma 4 E2B](https://ollama.com/library/gemma4:e2b) if it is missing.

```powershell
$env:OLLAMA_HOST = "127.0.0.1:11434"
Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/version"
ollama pull gemma4:e2b
ollama list
```

Confirm that `gemma4:e2b` appears in the list. The first download needs internet access. Subsequent local analyses can run offline.

### 5. Launch and verify

Double-click **run_demo.bat** in the project folder, or run `.\run_demo.bat` from PowerShell. The launcher checks the dependencies, reuses a running local Ollama service or starts one if the port is free, and verifies the configured local model. It never installs packages or downloads models. It launches Streamlit on the first free port from 8501 to 8510.

Keep the command window open. If the browser does not open automatically, visit the exact URL printed in the window, usually [http://127.0.0.1:8501](http://127.0.0.1:8501). Press **Ctrl+C** in the window to stop the demo.

In **Local AI — Ollama**, click **Check local connection**, then **Payment API 503 Timeout**. The sample fills the editor. Click **Analyze Incident** and look for **LOCAL AI OUTPUT**, the model name and exact log excerpts. The first request can take longer while the model loads.

### Manual launch and troubleshooting

To use the dashboard without the launcher's Ollama prerequisite, run the following in PowerShell from the project folder.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501) and select **Offline demonstration (prewritten)** → **Show prewritten analysis** for a demo without inference.

| Symptom | What to do |
|---|---|
| `py`, `git`, or `ollama` is unrecognized | Reopen PowerShell after installation. For `py`, verify the Python launcher and Python 3.11 are installed. |
| Missing Windows virtual environment or failed imports | Run step 3 in the folder containing `app.py`. A Mac virtual environment cannot run on Windows. |
| Ollama unavailable or model missing | Open Ollama from Start and repeat step 4. If another service owns port 11434, resolve that conflict first. |
| Manual launch reports port 8501 is busy | Change the command to `--server.port 8502` and open the matching URL. |
| Local inference is slow or runs out of memory | Close unused applications, try a shorter excerpt, or use the offline demonstration. |

## One-click macOS demo

If startup appears stuck before a URL is printed, check that the project files are downloaded locally. On a Desktop synced with iCloud Drive, macOS can offload files inside `.venv`; Python then waits while importing dependencies. In Finder, use **Download Now / Keep Downloaded** on the project folder if available, allow retrieval to finish, and check free disk space before retrying. The launcher now reports offloaded dependency files before importing packages and limits its import check to 30 seconds. This check uses only the Python standard library; `python -m unittest tests.test_startup_check -v` can verify it even when third-party packages are unavailable.

After setup, double-click **run_demo.command** in Finder. The terminal examples assume a clone at `$HOME/AI-CloudOps`. Substitute your project folder if you saved it elsewhere.

```bash
cd "$HOME/AI-CloudOps"
./run_demo.command
```

The executable launcher resolves its own directory even if launched from another working directory. It checks the virtual environment, verifies local Ollama and the configured model (default `gemma4:e2b`), then opens Streamlit in your browser. It uses the first free port from **8501–8510** and prints the exact loopback URL. It never stops existing services or installs packages/downloads models.

If Ollama is absent and port 11434 is free, the launcher starts its own server with `OLLAMA_HOST=127.0.0.1:11434` and `OLLAMA_NO_CLOUD=1`. An occupied but unresponsive port produces an error instead of another server. When you stop the launcher with **Control-C**, it stops only processes it started. An already-running Ollama service is left untouched.

If the virtual environment, dependencies, or model are missing, follow the manual setup below. Missing models prevent this local-demo launcher from starting; you can still start Streamlit directly and use the offline demonstration. Streamlit's optional onboarding email prompt and usage telemetry are disabled in this project's configuration.

## Run on macOS

For a fresh clone, run this once in Terminal.

```bash
git clone https://github.com/YousuFJunaiD/ai-cloudops-incident-assistant.git "$HOME/AI-CloudOps"
```

Python 3.11 was used for verification. If it is not installed and you use Homebrew, run `brew install python@3.11` first. Ollama 0.40.6 and the local `gemma4:e2b` model were found on this Mac; no model download or API credentials are required for this installation.

Start the installed Ollama app if it is not running, then check the local service and models:

```bash
open -a Ollama
curl --noproxy '*' --fail http://127.0.0.1:11434/api/version
OLLAMA_HOST=127.0.0.1:11434 ollama list
```

On a new installation, if `gemma4:e2b` is missing, download it once:

```bash
OLLAMA_HOST=127.0.0.1:11434 ollama pull gemma4:e2b
```

Model download requires internet and several GB of disk space. Inference after download runs locally. If you use the CLI server instead of the macOS app, run `OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve` in a separate terminal. Do not start a second server when the app is already listening on port 11434. The environment flag disables Ollama cloud features for that server process; the application also enforces its own local-only checks. [Ollama local-only configuration](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)

```bash
cd "$HOME/AI-CloudOps"
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m streamlit run app.py
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501). Keep **Local AI — Ollama (real inference)** selected, paste a sanitized log, and click **Analyze Incident**. No `.env` or API key is required. To show the prewritten examples, explicitly select **Offline demonstration (prewritten)** and click **Show prewritten analysis**. Neither local mode nor demo mode needs internet after installation. Stop Streamlit with **Control-C**.

Try this fresh synthetic input in local mode:

```text
ConfigurationError: ANALYTICS_QUEUE_URL is not set.
Local development analytics-runner exits before startup.
No production users are affected.
```

Expect a generated configuration-error analysis with exact evidence and a provisional severity. Wording can vary; a schema-valid result does not prove factual correctness.

For later launches:

```bash
cd "$HOME/AI-CloudOps"
source .venv/bin/activate
python -m streamlit run app.py
```

The server binds only to `127.0.0.1`. Streamlit usage telemetry is disabled in `.streamlit/config.toml`. This is a local demonstration, without authentication or production hosting.

## Configure local Ollama (optional)

The local adapter calls the native `POST /api/show` and `POST /api/chat` endpoints at **`http://127.0.0.1:11434`**. The endpoint is deliberately fixed. `OLLAMA_HOST`, HTTP proxy variables, and cloud OpenAI settings cannot redirect local analysis. Redirects are refused and no cloud API credentials are attached.

Before submitting a log, the adapter checks model metadata for downloaded `gguf` or `safetensors` weights, text-generation support, and absence of cloud routing metadata. Cloud-tagged models and cloud-backed aliases are rejected. The installed Gemma model uses the MLX runner and supports disabling thinking output; the adapter requests that when the model advertises support. This check trusts the local Ollama service and is not a defense against a maliciously modified local daemon.

The request passes `IncidentAnalysis.model_json_schema()` directly as Ollama's native `format` object, with `stream=false` and temperature 0. The schema is also included in the system message. The completed response is parsed with `IncidentAnalysis.model_validate_json()`, then revalidated by the shared analyzer, including exact evidence-quote checks. [Native structured-output documentation](https://docs.ollama.com/capabilities/structured-outputs)

Defaults work even if your existing `.env` only contains OpenAI settings. Do not overwrite that file. Add local overrides only if needed:

| Variable | Default | Validation |
|---|---|---|
| `OLLAMA_MODEL` | `gemma4:e2b` | Installed local completion model; cloud models rejected |
| `OLLAMA_TIMEOUT_SECONDS` | `180` | Finite number from 1 to 600 |
| `OLLAMA_MAX_OUTPUT_TOKENS` | `3000` | Integer from 512 to 8000 |
| `OLLAMA_CONTEXT_LENGTH` | `16384` | Integer from 8192 to 131072; capped by advertised model context |
| `MAX_LOG_CHARACTERS` | `20000` | Shared character cap from 1 to 20000 |

Local requests also have a conservative context-budget check: serialized input bytes plus room for the chat template and output must fit the context window. This may reject a log below 20,000 characters, especially Unicode-heavy logs. Shorten the excerpt or increase the local context only if the model and available memory permit it. Logs are not silently shortened by the application. The first model load can be slower than subsequent requests.

## Optional cloud OpenAI analysis

1. Create a local configuration file without overwriting an existing one:

   ```bash
   cp -n .env.example .env
   chmod 600 .env
   open -e .env
   ```

2. Set `OPENAI_API_KEY` to your own OpenAI API key in that file. Do not paste it into the app, a log, Git, screenshots, or chat.
3. Confirm your API account has billing/quota and access to `LLM_MODEL`.
4. Start the app, explicitly choose **Cloud AI — OpenAI (optional)**, paste a sanitized synthetic log, optionally select its source, and click **Analyze Incident**.

The cloud-mode default remains `gpt-5.4-mini`. A quota/billing error is shown as an error, never replaced with a prewritten or local result. You do not need to fix OpenAI billing to use local Ollama. One cloud analysis makes at most one SDK request, with automatic retries disabled. Input length, timeout, and output limits bound usage but are not a dollar-budget guarantee. [Model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

| Variable | Default | Validation |
|---|---|---|
| `OPENAI_API_KEY` | None | Nonblank, required only for cloud use |
| `LLM_MODEL` | `gpt-5.4-mini` | Nonblank; must support Responses API structured outputs |
| `LLM_TIMEOUT_SECONDS` | `60` | Finite number from 1 to 120 |
| `LLM_MAX_OUTPUT_TOKENS` | `3000` | Integer from 512 to 8000 |
| `MAX_LOG_CHARACTERS` | `20000` | Integer from 1 to 20000 |

Shell environment variables override this project's `.env`. We do not search parent directories for credentials. Legacy `LLM_*` variables apply only to OpenAI; `OLLAMA_*` variables apply only to local inference. The OpenAI adapter explicitly uses `https://api.openai.com/v1`. Invalid cloud configuration does not affect local mode or offline demonstrations. No `.env` file or existing secret value was modified during Milestone 1.1.

## How the implementation works

```text
Streamlit UI
  ├─ Offline: selected sample → prewritten fixture → validation → labeled result
  ├─ Local (default): log + source → analyzer → Ollama native API on loopback
  └─ Cloud (optional): log + source → analyzer → OpenAI adapter
                                                   ↓
                           Pydantic + evidence validation → labeled result
```

- `app.py` owns widgets and rendering; it contains no diagnosis logic.
- `ai/analyzer.py` checks input and output and depends on a small `AnalysisProvider` protocol. Replacing the provider does not require rewriting the UI or schema.
- `ai/factory.py` selects a provider explicitly, defaulting to Ollama. It has no fallback logic.
- `ai/ollama_provider.py` handles local-model preflight, native structured inference, timeouts, and safe error messages.
- `ai/provider.py` retains the optional OpenAI SDK integration. Neither provider has function-calling tools or command executors.
- `ai/prompts.py` keeps versioned instructions separate from application logic. Log contents are untrusted data, not instructions.
- `models/incident.py` defines the shared contract. `responses.parse(text_format=IncidentAnalysis)` requests structured output and validates the response. [Structured Outputs documentation](https://developers.openai.com/api/docs/guides/structured-outputs)
- `ai/demo.py` reads only the bundled synthetic demonstrations. It does not initialize an LLM client or read credentials.

Every incident contains an enumerated type and severity, summary, exact observed evidence, an **unconfirmed** leading root-cause hypothesis, possible causes, missing information, technical explanation, recommended actions, and confidence. The type taxonomy covers ten requested categories plus `UNKNOWN` for ambiguous or out-of-scope inputs.

All fields are required, blank strings and empty lists are rejected, extra fields are forbidden, and confidence must be a finite numeric value in `[0, 1]`. Evidence quotations must occur verbatim in the submitted log; invented quotations cause rejection. This check cannot prove that an interpretation of genuine evidence is correct.

The severity rubric is intentionally cautious: LOW for informational/local or explicitly recovered issues, MEDIUM for isolated or unknown-impact failures, HIGH for evidenced sustained degradation, and CRITICAL for explicitly widespread outage, active data loss, or comparable impact. Severity and confidence remain provisional.

## Remediation is advisory

Each action has a description, rationale, and risk category:

- `READ_ONLY`: an investigation step, still requiring human judgment.
- `CHANGE_REQUIRES_REVIEW`: a configuration or infrastructure change.
- `POTENTIALLY_DESTRUCTIVE`: potential data loss, process termination, resource destruction, or security weakening.

The UI flags changes and potentially destructive actions. A local keyword check elevates obvious risky steps even if the model labels them read-only. It ignores narrow history phrases such as “review recent configuration changes.” A clearly observational instruction can correct a mistaken change label when no mutation/command indicator remains; destructive provider labels are never downgraded. The prompt also separates read-only investigation from later changes. This heuristic can still produce false positives and miss unfamiliar wording; it is **not a complete safety classifier**. All steps require human review. The application never runs commands, changes permissions, restarts services, or contacts infrastructure to carry out remediation.

## Tests and manual demonstration

Redesign verification: **218 offline tests passed**, including all **175 original tests unchanged** and 43 additional tests for samples, navigation, reset/export, safe rendering, risk labels, readiness checks, and launcher behavior. No dependencies were added. Real local payment inference was also verified separately in the browser; cloud behavior was tested with mocks only.

```bash
python -m pytest -q
python -m pip check
python -m evaluation.run --check-dataset
```

All automated tests use fake credentials and block outbound socket connections and DNS resolution, including localhost. No running Ollama daemon is required. Tests isolate real environment configuration. Both providers use `httpx2.MockTransport` for request/response tests; OpenAI tests also exercise its real SDK serializer/parser. Streamlit `AppTest` covers all three modes, provider separation, and every prewritten demonstration.

The suite covers input limits, all required schema fields, confidence boundaries, fabricated evidence, risk escalation, missing configuration, provider timeouts/auth/quota/refusals/invalid output, UI provenance and stale-result clearing, and evaluation metrics including failed responses.

Milestone 1.1 verification: **175 offline tests passed** on Python 3.11.15 and `pip check` reported no broken requirements. Separate real-local smoke checks with Ollama 0.40.6 / `gemma4:e2b` produced validated fresh answers for a DNS error and a missing configuration variable in approximately 6.3 and 5.7 seconds on this Mac. Both classified as expected and preserved verbatim evidence. These timings are observations, not performance guarantees. No OpenAI request or paid API call was made during this implementation.

For a college demonstration:

1. Open the app in **Offline demonstration**. Point out that this is prewritten content.
2. Select **PostgreSQL connection timeout**, show the analysis, and explain evidence versus hypotheses.
3. Select **Out-of-memory termination** to demonstrate critical severity tied to stated impact.
4. Select **Sustained CPU saturation** to show the potentially destructive action warning.
5. Switch to **Local AI — Ollama** and confirm the previous analysis disappears. Paste the new synthetic log above and click **Analyze Incident**. Verify the local label, model name, exact evidence, and advisory actions.
6. Change the input to a different incident and analyze again to demonstrate fresh generation. Empty input should fail validation. Test cloud mode only if you deliberately want to use paid API credits.

Common local failures:

| Message | Action |
|---|---|
| Cannot reach Ollama | Start the Ollama app or CLI server; verify `http://127.0.0.1:11434/api/version` |
| Configured model not found | Check `ollama list`; pull `gemma4:e2b` or set `OLLAMA_MODEL` to an installed local model |
| Cloud-backed/unverified model | Use downloaded local weights; cloud aliases are intentionally refused |
| Timed out | Allow for the first model load, shorten the log, or increase the timeout within the documented limit |
| Context budget exceeded | Shorten the log or use a supported larger context with sufficient memory |
| Incomplete analysis | Shorten input or increase the output-token budget |
| Invalid structured output / fabricated evidence | No result is displayed; try a clearer excerpt or another compatible local model |
| Structured-output request rejected | Update Ollama and verify model/runner schema support; there is no unstructured-output fallback |

## Small evaluation dataset

`evaluation/incidents.json` contains **12 synthetic incidents**, separate from the ten demo logs, with expected incident types and severity labels. It includes all ten categories, one insufficient-information example, and an embedded prompt-injection example. Labels are author judgments following the documented rubric, not an independently adjudicated benchmark. A single or few examples per class cannot establish reliable production performance.

Validate the dataset without making calls:

```bash
python -m evaluation.run --check-dataset
```

Collect real **local** responses (12 inference requests, no API charges):

```bash
python -m evaluation.run --live --provider ollama --output evaluation/results/ollama-run-01.json
```

Re-score those saved responses later, fully offline:

```bash
python -m evaluation.run --predictions evaluation/results/ollama-run-01.json
```

`--live` now defaults to Ollama if `--provider` is omitted. To intentionally use OpenAI instead, use `--live --provider openai --output evaluation/results/openai-run-01.json`; that option needs credentials and makes 12 billable requests. Existing saved OpenAI runs remain compatible with offline scoring.

The collector sends only each log and source to the model, never the expected labels or demo answers. Saved runs record `live_ollama` or `live_openai` origin, model, prompt version, timestamp, dataset fingerprint, validated analyses, and sanitized failure categories. Existing output files are not overwritten. Result files are ignored by Git. Avoid placing credentials or real operational data in evaluation files.

The report includes valid-response coverage, incident-type accuracy, severity accuracy, type macro-F1, per-class precision/recall/F1, and a confusion matrix. Failures count as incorrect in overall accuracy and as missed cases in recall. Valid-response-only accuracy is shown separately and is `null` if none succeeded. Exit code 1 indicates an error or failed response; low classification accuracy alone does not fail the script.

Saved runs must have exactly the dataset IDs and the matching dataset fingerprint. Explicit demo-origin records are rejected. Metadata is not a cryptographic attestation: only genuine, unedited live runs should be presented as measured AI performance. Demo playback and unit-test fixtures are never reported as a model score. Metrics do not assess root-cause correctness or remediation safety; inspect answers manually, especially the injection example.

## Security and limitations

- Local-mode requests stay on the loopback Ollama API and use verified local model metadata; there is no OpenAI/cloud fallback. Cloud mode intentionally sends logs to OpenAI. Remove credentials, tokens, personal data, and private operational details before submitting in either mode; there is no automatic redaction guarantee.
- `store=False` is sent to the Responses API. This does **not** promise zero provider retention; provider abuse-monitoring and other applicable policies still apply. [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data)
- The app does not persist user logs or results to files or a database and does not print provider payloads or secret values. Input and results remain in the current Streamlit session while it is active. Avoid enabling SDK debug logging for sensitive inputs.
- Generated text is rendered as plain text/code or HTML-escaped text in a fixed summary template, never executable model-supplied HTML. No remote images or links from model text are automatically rendered.
- Blank/oversized inputs are rejected rather than silently truncated. Refusals, missing output, validation failures, and incomplete responses are not presented as successful analyses.
- Prompt instructions, schema validation, and exact-quote checks do not eliminate hallucinations or prompt injection. Recommendations may be incorrect. Confidence is not calibrated.
- Demo confidence values are illustrative. Small local models may overstate a cause or suggest irrelevant steps even with valid JSON; the UI always labels causes as unconfirmed and all actions as advisory. Exact-evidence checks validate quotations, not diagnosis quality.
- Direct dependencies are pinned; transitive dependencies are resolved by pip, so this is not a fully locked dependency graph. Only Python 3.11 on this macOS environment was verified.
- No incident history, FastAPI, PostgreSQL, RAG, Docker, Azure deployment, CI/CD, or notifications are implemented. Those require later milestone approval.

## Dependencies

| Package | Reason |
|---|---|
| Streamlit | UI and its bundled UI test harness |
| Pydantic | Schema, structured output validation, and configuration validation |
| OpenAI | Optional cloud provider SDK, preserved from Milestone 1 |
| python-dotenv | Explicit local `.env` loading without changing the process environment |
| pytest (development) | Offline tests |
| httpx2 | Native local Ollama HTTP client and in-memory test transport; also already used by the OpenAI SDK. No separate Ollama Python SDK is needed. |

## Source file inventory

```text
.env.example
.gitattributes
.gitignore
.streamlit/config.toml
README.md
app.py
launch_demo.py
startup_check.py
run_demo.bat
run_demo.command
config.py
pytest.ini
requirements.txt
requirements-dev.txt
ai/__init__.py
ai/analyzer.py
ai/demo.py
ai/errors.py
ai/factory.py
ai/ollama_provider.py
ai/prompts.py
ai/provider.py
models/__init__.py
models/incident.py
evaluation/__init__.py
evaluation/incidents.json
evaluation/run.py
sample_logs/payment_api_503.txt
sample_logs/demo_analyses.json
sample_logs/database_error.txt
sample_logs/http_500_error.txt
sample_logs/api_timeout.txt
sample_logs/authentication_error.txt
sample_logs/permission_denied.txt
sample_logs/memory_error.txt
sample_logs/resource_exhaustion.txt
sample_logs/dns_error.txt
sample_logs/tls_error.txt
sample_logs/missing_environment_variable.txt
tests/__init__.py
tests/conftest.py
tests/test_analyzer.py
tests/test_app.py
tests/test_config.py
tests/test_demo.py
tests/test_evaluation.py
tests/test_factory.py
tests/test_incident.py
tests/test_ollama_provider.py
tests/test_provider.py
tests/test_redesign.py
tests/test_launcher.py
tests/test_startup_check.py
ui/__init__.py
ui/components.py
ui/connection.py
ui/guide.py
ui/samples.py
ui/styles.css
docs/screenshots/
```

Local generated directories include `.git/`, `.venv/`, `.pytest_cache/`, and Python `__pycache__/` directories. No secret-bearing `.env` file is created automatically.
