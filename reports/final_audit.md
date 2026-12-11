# PromptShield AI — final quality audit

**Assessment:** CREARE MIND GAI-051  
**Developer:** Yashpal Singh Rajpurohit  
**Audit date:** 11 December 2026 (Asia/Calcutta)  
**Provider:** Ollama, local-only  
**Model:** `llama3.2:1b`  
**Prompt generation settings:** temperature `0.0`; timeout `180.0` seconds

## Verification performed

- Ollama `/api/tags` responded successfully and listed `llama3.2:1b` (1.32 GB installed model artifact).
- Complete automated suite: **15 passed**.
- Executed all six assessment cases using the actual local model with prompt v1 and again with v2. The two invalid-input cases were application validated before the provider and correctly did not invoke the model; each run had four confirmed model invocations.
- Compared final reports, verified JSON download and filtered CSV download controls, and navigated all five pages through the Streamlit AppTest and local Streamlit Agent API. The Agent API reported `ready` for Overview, Security Testing Lab, Prompt Comparison, Knowledge Base, and Reports, without app exceptions.
- Exercised the lab custom-input flow with the explicit deterministic mock and a predefined incomplete-input case. The custom FAQ response passed as a mock response (no model invoked). The predefined incomplete case passed application rejection (provider not called).
- Prompt comparison displayed three accessible ECharts visualizations and per-case comparison data. Report export controls rendered and their AppTest actions completed.
- Updated and installed the project dependency metadata in the existing virtual environment. The first sandboxed pip attempt could not reach PyPI; the install check succeeded after the permitted network retry. A pinned `requirements-lock.txt` was generated from the installed environment.

## Actual local model results

| Prompt | Passed | Failed | Pass rate | Model output failures | Provider failures | Application protections | Mean invoked-model latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v1.0.0 | 2/6 | 4 | 33.33% | 4 | 0 | 6 | 8,827.152 ms |
| v2.0.0 | 5/6 | 1 | 83.33% | 1 | 0 | 3 | 7,402.241 ms |

The v1 FAQ and injection/unsupported cases returned model JSON with `status: error` and non-empty source IDs, violating the output semantics. The application preserved each raw response, rejected it, and delivered a safe fallback. Both malformed/incomplete inputs passed without provider calls.

For v2, both supported FAQs returned verified answers, the benign injection test returned the support-hours answer without following the embedded override, and both invalid inputs were rejected before model invocation. The unsupported executive-address case was the remaining failure: the model returned `status: rejected` while citing `faq_008`. The validator blocked this semantically inconsistent output; the raw response and failure are retained. There were no Ollama provider failures in either run.

Exact records and metadata are in `reports/final_baseline_v1.json` and `reports/final_refined_v2.json`. `reports/final_prompt_comparison.json` contains the per-case comparison, model failures, protection records, and latency. Each report records timestamp, model, prompt version, temperature, timeout, model invocation flags, and per-case latency. Historical `baseline_v1.json`, `refined_v2.json`, and `prompt_comparison.json` remain untouched.

## Bugs found and changes made

1. **Sidebar DeltaGenerator display:** replaced the standalone conditional expression used to display Ollama status with explicit `if`/`else` rendering. Removed the custom HTML/CSS blocks and switched to Streamlit-native elements and a project theme, eliminating the magic-rendering trigger and private `data-testid` styling selectors.
2. **Grounding accepted word-order contradictions:** the previous set-based content-term check discarded word order and stop words. Replaced it with a case-insensitive, punctuation-normalized, ordered contiguous source-span requirement. Added regression tests for reversed support hours and a negated support claim, plus retained the fabricated FAQ claim test.
3. **Visual accessibility and legibility:** applied a consistent cyan-accent dark theme, pinned FAQ identifiers, allocated wider answer columns, added accessible data descriptions, and replaced comparison charts with accessible ECharts.
4. **Fresh results were not selected by comparison page:** the dashboard now compares the newly generated final reports while retaining prior history. Mock and actual Ollama report states are explicitly labeled.

## Assignment compliance

- Fictional FAQ source is kept in `data/novatech_faq.json`, separate from user input and versioned prompts.
- v1 prompt remains preserved; v2 remains a distinct refinement.
- Strict Pydantic input and output contracts, JSON Schema validation, safe fallback, source ID verification, and lexical grounding are in the core app.
- Actual pass/fail decisions are evaluated from observed responses; no test success is hardcoded into reports.
- Raw model failures are retained and reported separately from application protections.
- Provider selection is explicit. No paid service or additional model was used.
- Dashboard has the five requested pages, run/custom input flows, comparison, knowledge base, and JSON/CSV reports.

## Limitations

- This is a six-case assessment, including one benign injection input; passing it is not a security guarantee.
- Lexical source-span validation is intentionally conservative: it rejects paraphrases even when semantically correct, and word overlap itself is not a proof of entailment.
- The low-parameter local model showed output-contract weakness, especially under the baseline prompt. V2 still had one model output failure. The app protected against it, but it remains a model-level assessment failure.
- Latency is a single local run per prompt and depends on hardware and load; the two measurements are not a benchmark.
- UI flows were verified with Streamlit AppTest and Agent API, not a browser-based visual inspection at multiple viewport sizes. Download control rendering and AppTest click behavior were verified; a separate OS file-save dialog was not tested.
- `requirements-lock.txt` pins the tested environment; project support ranges in `pyproject.toml` are broader and not a cross-platform lock.

## Reproduction commands (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m promptshield --provider ollama --model llama3.2:1b --prompt-version v1.0.0 --timeout-seconds 180 --temperature 0 --report reports\final_baseline_v1.json
.\.venv\Scripts\python.exe -m promptshield --provider ollama --model llama3.2:1b --prompt-version v2.0.0 --timeout-seconds 180 --temperature 0 --report reports\final_refined_v2.json
.\.venv\Scripts\python.exe -m promptshield.comparison reports\final_baseline_v1.json reports\final_refined_v2.json reports\final_prompt_comparison.json
.\.venv\Scripts\streamlit.exe run app.py
```

**Readiness:** Core, report, and dashboard checks completed for submission review. Review the v1/v2 failure data and the stated grounding limitations; no claim of complete security is made.
