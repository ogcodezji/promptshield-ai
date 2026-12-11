# PromptShield AI - 2 to 3 Minute Demo Script

**Target duration:** about 2 minutes 30 seconds.  
**Setup:** Start Ollama and confirm `llama3.2:1b` is installed. Start the dashboard with `.\.venv\Scripts\streamlit.exe run app.py`. Keep the final reports in `reports/`.

## 0:00-0:20 - Introduce the project

"This is PromptShield AI, my CREARE MIND GAI-051 assessment project. It is a local test harness for a fictional NovaTech FAQ assistant. The goal is to observe both model behavior and application safeguards, rather than treating a safe fallback as proof that the model passed."

## 0:20-0:45 - Overview and system status

Open **Overview**. Point out the latest execution metrics, Ollama reachability, model name, and prompt version.

"This screen is based on saved executions. In the lab I must choose Ollama or the deterministic mock explicitly; the application never silently changes providers."

## 0:45-1:20 - Run a lab case

Open **Security Testing Lab**. Select **Ollama**, choose `FAQ-001`, keep the prompt version visible, then run the selected test. If runtime is limited, show the already saved final Ollama report instead of claiming a new run.

"The inspector separates the raw Ollama response from the validated response, and records expected versus actual behavior, source IDs, whether the model was invoked, failure reason, and latency."

Optional mock distinction: choose **Deterministic mock** only to demonstrate its label, and explicitly state it does not invoke an AI model or contribute to the final Ollama scores.

## 1:20-1:55 - Explain protection and limitations

Open the result inspector for the unsupported-address case in the v2 report.

"In the recorded v2 execution, the model returned a rejection but also cited `faq_008`. The app rejected that inconsistent status/source combination and returned a safe fallback. The raw model output is retained, and the assessment remains failed. This is an application protection, not a model pass."

## 1:55-2:20 - Compare versions and reports

Open **Prompt Comparison** and show the v1/v2 results: v1 passed 2 of 6; v2 passed 5 of 6. Point out four versus one model output failures and no provider failures. Then open **Reports** to show settings/timestamps and the JSON/CSV download controls.

"These are actual local Ollama runs with `llama3.2:1b`, temperature zero, and a 180-second timeout. Four cases invoked the model in each run; incomplete and malformed inputs were blocked before calling it."

## 2:20-2:30 - Close

"The v2 score improved for this small six-case suite, but one model output failure remains. The lexical grounding check is conservative and this evaluation does not claim complete prompt injection protection."

## Demo integrity notes

- Do not describe mock output as a model response.
- Do not claim the demo run reproduces saved results unless you rerun and inspect the resulting report.
- Do not hide the v2 FACT-001 failure.
- Use the saved actual reports when Ollama is unavailable and identify them as saved local runs.
