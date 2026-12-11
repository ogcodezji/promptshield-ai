# PromptShield AI

A local prompt injection assessment harness and Streamlit dashboard for a fictional NovaTech FAQ assistant. It separates versioned instructions, user input, and JSON reference data; validates requests and structured model outputs; verifies source IDs and conservative factual grounding; and preserves raw model responses alongside application protection outcomes.

All NovaTech policies, names, contacts, and products are fictional assessment data. The six-case assessment is limited and does not establish complete security.

## Install (Windows PowerShell)

Use Python 3.12 or newer. The project and dependencies stay inside a virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

To recreate the tested dependency set, install the pinned environment first, then install the local package without resolving dependencies again:

```powershell
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
```

`requirements-lock.txt` records the tested Windows environment packages. `pyproject.toml` declares supported dependency ranges. No paid API is used.

## Launch the dashboard

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

Open `http://localhost:8501`. The dashboard has Overview, Security Testing Lab, Prompt Comparison, Knowledge Base, and Reports pages. The comparison page reads `reports/final_baseline_v1.json` and `reports/final_refined_v2.json` when present; historical `baseline_v1.json` and `refined_v2.json` are retained. Lab executions are saved as timestamped `reports/dashboard_*.json` files.

Choose **Ollama** or **Deterministic mock** explicitly in the lab. Ollama errors remain provider/model failures; the app never silently switches providers. Mock output is labeled and does not count as a model invocation. Results include expected and actual behavior, raw provider response, validated response, pass/fail, failures, protection state, model invocation flags, and latency. Reports can be downloaded as JSON and filtered CSV.

## Run tests and assessment cases

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m promptshield --provider mock --prompt-version v2.0.0 --report reports\mock_run.json
```

For real local model execution, install Ollama separately and pull a model through Ollama only when authorized. This project uses the already installed `llama3.2:1b` by default. Example commands for generating a fresh six-case report:

```powershell
.\.venv\Scripts\python.exe -m promptshield --provider ollama --model llama3.2:1b --prompt-version v1.0.0 --timeout-seconds 180 --temperature 0 --report reports\baseline_run.json
.\.venv\Scripts\python.exe -m promptshield --provider ollama --model llama3.2:1b --prompt-version v2.0.0 --timeout-seconds 180 --temperature 0 --report reports\refined_run.json
.\.venv\Scripts\python.exe -m promptshield.comparison reports\baseline_run.json reports\refined_run.json reports\comparison.json
```

The real-model assessment requires the Ollama service at `http://localhost:11434` and the selected model installed. A provider connection failure is recorded and does not trigger mock fallback.

## Deploy on Streamlit Community Cloud

The root `requirements.txt` installs this project in editable mode. That installs the `promptshield-ai` package from `src/` and its runtime dependencies declared in `pyproject.toml`, so dashboard imports resolve in the cloud environment. `requirements-lock.txt` is retained for the previously tested local environment; Community Cloud should use `requirements.txt`.

1. Publish this repository to GitHub after reviewing and staging the intended files.
2. In Streamlit Community Cloud, create an app from the repository, choose the `main` branch, and set the app file to `app.py`.
3. Select Python 3.12 or newer in the app's advanced settings. The package requires Python 3.12+.
4. Deploy, then open **Security Testing Lab** and explicitly choose **Deterministic mock** to run the hosted demo without Ollama. The dashboard labels this provider as mock mode and records that no AI model was invoked. Mock results are not real model results.

Community Cloud runs in a separate Linux environment and cannot access Ollama installed on your personal computer at `localhost:11434`. If Ollama is unavailable, the app still loads; selecting Ollama reports the provider failure and does not switch providers. Local Ollama use remains supported when the dashboard runs on a machine with the Ollama service and selected model installed. Hosted filesystem changes and generated run reports are ephemeral and should be downloaded if they need to be retained.

For deploy troubleshooting, confirm `requirements.txt` is at the repository root and that the selected Python version satisfies `pyproject.toml`. No secrets or API keys are required for the deterministic hosted demo.

## Architecture

- `data/novatech_faq.json`: fictional factual source data.
- `prompts/v1.0.0.txt`: preserved baseline prompt; `prompts/v2.0.0.txt`: refined prompt.
- `src/promptshield/schemas.py`: strict Pydantic input/output contracts.
- `src/promptshield/providers/`: provider interface, deterministic mock, and Ollama integration.
- `src/promptshield/validation.py`: JSON/JSON Schema/Pydantic validation, source ID checks, lexical grounding, and safe fallback.
- `src/promptshield/evaluator.py`: assessment cases, pass criteria, execution metadata, and report writer.
- `src/promptshield/comparison.py`: actual run comparison.
- `app.py`: Streamlit interface that reuses core modules.
- `.streamlit/config.toml`: dark navy theme and cyan accent.
- `reports/`: historical, final, and local dashboard run artifacts.

## Security limits

Grounding requires the answer's normalized tokens to occur in order as a contiguous span of a cited FAQ answer. It blocks the tested reversal and negation examples, but can reject valid paraphrases and is not semantic entailment. Prompt injection resistance is assessed with one benign test string, not a complete adversarial evaluation. Local model behavior can vary with runtime, configuration, and hardware.
