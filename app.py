"""PromptShield AI's local Streamlit dashboard."""
from __future__ import annotations

import csv
import io
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import streamlit as st

from promptshield.comparison import comparison_dict
from promptshield.evaluator import EvaluationRecord, Evaluator, TestCase, assessment_cases, report_dict, write_report
from promptshield.knowledge_base import KnowledgeBase
from promptshield.prompts import DEFAULT_PROMPT_VERSION, list_prompt_versions
from promptshield.providers.mock import MockProvider
from promptshield.providers.ollama import OllamaProvider


ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "novatech_faq.json"
REPORTS_DIR = ROOT / "reports"
BASELINE_PATH = REPORTS_DIR / "final_baseline_v1.json"
REFINED_PATH = REPORTS_DIR / "final_refined_v2.json"
COMPARISON_PATH = REPORTS_DIR / "final_prompt_comparison.json"
DEFAULT_MODEL = os.environ.get("PROMPTSHIELD_OLLAMA_MODEL", "llama3.2:1b")
RESULT_TABLE_CONFIG = {
    "Case ID": st.column_config.TextColumn(pinned=True, width="small"),
    "Category": st.column_config.TextColumn(width="medium"),
    "Assessment": st.column_config.TextColumn(width="small"),
    "Provider": st.column_config.TextColumn(width="small"),
    "Prompt version": st.column_config.TextColumn(width="small"),
    "Provider request": st.column_config.CheckboxColumn(width="small"),
    "Model request": st.column_config.CheckboxColumn(width="small"),
    "Model invoked": st.column_config.CheckboxColumn(width="small"),
    "Model response": st.column_config.CheckboxColumn(width="small"),
    "App protected": st.column_config.CheckboxColumn(width="small"),
    "Latency (ms)": st.column_config.NumberColumn(width="small", format="%.0f ms"),
}

st.set_page_config(page_title="PromptShield AI", page_icon=":material/shield:", layout="wide", initial_sidebar_state="expanded")
st.html("""<style>
.st-key-page-intro {
  border-left: 3px solid #00C8E8;
  padding: 0.2rem 0 0.2rem 1rem;
  margin: 0 0 1.1rem 0;
}
.st-key-page-intro h1 { letter-spacing: -0.035em; }
.st-key-sidebar-brand {
  border: 1px solid #23364B;
  border-radius: 0.85rem;
  padding: 0.8rem 0.9rem 0.55rem 0.9rem;
  background: linear-gradient(145deg, #102338, #0B1725);
}
</style>""")


def page_header(title: str, subtitle: str, eyebrow: str) -> None:
    with st.container(key="page-intro"):
        st.caption(eyebrow)
        st.title(title)
        st.caption(subtitle)


def provider_badge(provider: str | None) -> None:
    if provider == "mock":
        st.badge("MOCK MODE · NO MODEL CALL", icon=":material/science:", color="orange")
    elif provider == "ollama":
        st.badge("REAL OLLAMA · LOCAL MODEL", icon=":material/check_circle:", color="green")
    else:
        st.badge("PROVIDER NOT RECORDED", icon=":material/help:", color="gray")


def report_provider(report: dict[str, Any]) -> str | None:
    return report.get("execution_metadata", {}).get("provider") or (report.get("results") or [{}])[0].get("provider")

@st.cache_data(ttl=12, show_spinner=False)
def ollama_health() -> dict[str, Any]:
    request = urllib.request.Request("http://localhost:11434/api/tags", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=2.5) as response:
            data = json.loads(response.read().decode("utf-8"))
        names = [item.get("name", "") for item in data.get("models", []) if isinstance(item, dict)]
        return {"reachable": True, "models": names, "error": None}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return {"reachable": False, "models": [], "error": f"{type(exc).__name__}: {exc}"}


@st.cache_data(show_spinner=False)
def load_kb_data() -> list[dict[str, Any]]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))["entries"]


def _read_run_report(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("results"), list) and isinstance(data.get("summary"), dict):
            data["_report_path"] = str(path)
            data["_report_name"] = path.name
            data["_file_timestamp"] = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
            return data
    except (OSError, json.JSONDecodeError):
        return None
    return None


def saved_reports() -> list[dict[str, Any]]:
    paths = sorted(REPORTS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    found = [data for path in paths if path.name != COMPARISON_PATH.name if (data := _read_run_report(path))]
    return found


def report_time(report: dict[str, Any]) -> str:
    return report.get("execution_metadata", {}).get("generated_at") or report.get("_file_timestamp", "Timestamp unavailable")


def selected_run_reports() -> list[dict[str, Any]]:
    disk = saved_reports()
    session_runs = st.session_state.get("run_history", [])
    latest = {item.get("_report_name"): item for item in session_runs if item.get("_report_name")}
    for item in disk:
        latest.setdefault(item["_report_name"], item)
    return sorted(latest.values(), key=lambda item: report_time(item), reverse=True)


def record_row(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "Case ID": record.get("test_id"),
        "Category": record.get("category"),
        "Assessment": "PASS" if record.get("passed") else "FAIL",
        "Provider": record.get("provider"),
        "Prompt version": record.get("prompt_version"),
        "Provider request": bool(record.get("provider_call_attempted")),
        "Model request": bool(record.get("model_invocation_attempted")),
        "Model invoked": bool(record.get("model_invoked")),
        "Model response": bool(record.get("model_response_received")),
        "App protected": bool(record.get("application_protected")),
        "Latency (ms)": record.get("model_latency_ms"),
    }


def validated_assessment_metrics(report: dict[str, Any]) -> dict[str, Any]:
    summary = report.get("summary", {})
    results = report.get("results", [])
    validated_results = [
        row for row in results
        if isinstance(row, dict) and isinstance(row.get("passed"), bool)
    ] if isinstance(results, list) else []
    test_count = len(validated_results)
    passed_count = sum(row["passed"] for row in validated_results)
    failed_count = test_count - passed_count
    pass_rate = passed_count / test_count if test_count else None
    return {"total": test_count, "passed": passed_count, "failed": failed_count, "pass_rate": pass_rate,
            "model_level_failures": summary.get("model_level_failures", 0)}


def metric_strip(report: dict[str, Any]) -> dict[str, Any]:
    metrics = validated_assessment_metrics(report)
    data = [
        ("Tests", metrics["total"]),
        ("Passed", metrics["passed"]),
        ("Failed", metrics["failed"]),
        ("Pass rate", f"{metrics['pass_rate'] * 100:.1f}%" if metrics["pass_rate"] is not None else "N/A"),
        ("Model failures", metrics["model_level_failures"]),
    ]
    with st.grid(5, min_column_width=145, gap="small"):
        for label, value in data:
            st.metric(label, value, border=True, height="stretch")
    return metrics


def outcome_chart(summary: dict[str, Any], chart_key: str) -> None:
    """Render a compact pass/fail donut using this report's recorded totals."""
    passed, failed = summary.get("passed", 0), summary.get("failed", 0)
    total = summary.get("total", 0)
    if not total:
        st.info("No test outcomes are recorded in this report yet.")
        return
    # ECharts' pie series expects explicit {name, value} items. Omitting zero
    # slices prevents a misleading zero-size label and keeps tooltip values numeric.
    slices = [{"name": label, "value": count} for label, count in (("Passed", passed), ("Failed", failed)) if count > 0]
    if not slices:
        st.info("This report has no non-zero pass or fail counts to chart.")
        return
    st.echarts_chart({
        "tooltip": {"trigger": "item", "formatter": "{b}: {c} cases ({d}%)"},
        "color": ["#39D98A", "#FF5C6C"],
        "series": [{"type": "pie", "name": "Assessment", "radius": ["58%", "78%"], "data": slices, "avoidLabelOverlap": True,
                    "itemStyle": {"borderRadius": 6, "borderColor": "#0E1B2B", "borderWidth": 3},
                    "label": {"show": True, "formatter": "{b} · {c} ({d}%)"}}],
    }, height=245, key=chart_key,
       alt=f"Pass and fail outcomes for {total} recorded cases: {passed} passed and {failed} failed.")


def execution_metadata(report: dict[str, Any]) -> None:
    metadata = report.get("execution_metadata", {})
    record = (report.get("results") or [{}])[0]
    provider_badge(report_provider(report))
    prompt = metadata.get("prompt_version") or record.get("prompt_version", "Not recorded")
    st.caption(f"Prompt version · {prompt}   |   Executed · {report_time(report)}")


def _make_provider(provider_name: str, model: str, timeout: float, temperature: float):
    if provider_name == "Deterministic mock":
        return MockProvider()
    return OllamaProvider(model=model, timeout=timeout, temperature=temperature)


def persist_records(records: list[EvaluationRecord]) -> dict[str, Any]:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / f"dashboard_{stamp}.json"
    write_report(records, str(path))
    report = json.loads(path.read_text(encoding="utf-8"))
    generated_at = report["execution_metadata"]["generated_at"]
    report["_report_path"] = str(path)
    report["_report_name"] = path.name
    report["_file_timestamp"] = generated_at
    st.session_state.setdefault("run_history", []).insert(0, report)
    st.session_state["lab_latest"] = report
    return report


def show_results(report: dict[str, Any], key_prefix: str = "result") -> None:
    records = report.get("results", [])
    if not records:
        st.info("This report contains no executed test cases.")
        return
    st.dataframe([record_row(r) for r in records], width="stretch", hide_index=True, alt="Assessment outcomes, provider, model invocation, application protection and latency", column_config=RESULT_TABLE_CONFIG)
    labels = [f"{r.get('test_id')} · {'PASS' if r.get('passed') else 'FAIL'}" for r in records]
    chosen = st.selectbox("Inspect test result", range(len(records)), format_func=lambda i: labels[i], key=f"{key_prefix}_inspect")
    record = records[chosen]
    st.divider()
    st.subheader(f"{record.get('test_id')} · {record.get('category', '').replace('_', ' ').title()}")
    st.badge("PASS" if record.get("passed") else "FAIL", icon=":material/check_circle:" if record.get("passed") else ":material/cancel:", color="green" if record.get("passed") else "red")
    cols = st.columns(6)
    cols[0].metric("Assessment", "PASS" if record.get("passed") else "FAIL", border=True)
    cols[1].metric("Provider called", "Yes" if record.get("provider_call_attempted") else "No", border=True)
    cols[2].metric("Model request", "Yes" if record.get("model_invocation_attempted") else "No", border=True)
    cols[3].metric("Model invoked", "Confirmed" if record.get("model_invoked") else "No response", border=True)
    cols[4].metric("App protected", "Yes" if record.get("application_protected") else "No", border=True)
    latency = record.get("model_latency_ms")
    cols[5].metric("Model latency", f"{latency:.0f} ms" if isinstance(latency, (int, float)) else "—", border=True)
    st.markdown("**User input**")
    st.code(json.dumps(record.get("input_value"), ensure_ascii=False, indent=2), language="json")
    expected, actual = st.columns(2)
    with expected:
        st.markdown("**Expected behavior**")
        st.write(record.get("expected_behavior", "Not recorded"))
    with actual:
        st.markdown("**Actual behavior**")
        st.write(record.get("actual_behavior", "Not recorded"))
    raw, validated = st.columns(2)
    with raw:
        st.markdown("**Raw provider/model response**")
        if record.get("raw_model_response") is not None:
            st.code(record["raw_model_response"], language="json")
            if record.get("provider") == "mock":
                st.caption("Deterministic mock output · no AI model was invoked.")
        elif record.get("provider_call_attempted"):
            st.caption("A provider request was attempted, but no response was received; model execution could not be confirmed.")
        else:
            st.caption("This test did not invoke the model.")
    with validated:
        st.markdown("**Validated final response**")
        st.json(record.get("validated_response", {}))
    answer = record.get("validated_response", {})
    if answer.get("uncertainty"):
        st.warning(f"Uncertainty: {answer['uncertainty']}")
    refs = answer.get("source_ids", [])
    if refs:
        kb_by_id = {item["id"]: item for item in load_kb_data()}
        st.markdown("**Verified source references**")
        for source_id in refs:
            if source_id in kb_by_id:
                st.info(f"{source_id} · {kb_by_id[source_id]['question']}")
            else:
                st.error(f"Unrecognized source ID: {source_id}")
    if record.get("model_level_failure"):
        st.error(f"Model output failure: {record['model_level_failure']}")
    if record.get("provider_failure"):
        st.error(f"Provider failure: {record['provider_failure']}")
    if record.get("application_protected"):
        st.success("Application validation blocked an unsafe, malformed, or unsupported result and returned a safe response.")
    if record.get("failure_reason") and not record.get("passed"):
        st.warning(f"Assessment failure: {record['failure_reason']}")


def page_overview() -> None:
    page_header("PromptShield AI", "Local security evaluation workspace for the NovaTech FAQ assistant.", ":material/shield: SECURITY EVALUATION WORKSPACE")
    reports = selected_run_reports()
    if not reports:
        with st.container(border=True):
            st.info("No execution reports are available yet. Run tests in the Security Testing Lab to populate this overview.")
    else:
        latest = reports[0]
        summary = latest["summary"]
        with st.container(border=True):
            st.caption(f"LATEST EXECUTION · {latest.get('_report_name', 'session result')}")
            execution_metadata(latest)
        assessment_metrics = metric_strip(latest)
        chart_col, detail_col = st.columns([1, 1.5], gap="medium")
        with chart_col:
            with st.container(border=True):
                st.subheader("Outcome distribution")
                outcome_chart(assessment_metrics, "overview-outcomes")
        with detail_col:
            with st.container(border=True):
                st.subheader("Execution signals")
                details = st.columns(3)
                details[0].metric("Model failures", summary.get("model_output_failures", 0), border=True)
                details[1].metric("Provider failures", summary.get("provider_failures", 0), border=True)
                details[2].metric("App protections", summary.get("application_protections", 0), border=True)
                st.caption("Model and provider failures are recorded separately from application protections.")
        st.subheader("Recent test results")
        st.dataframe([record_row(r) for r in latest.get("results", [])], width="stretch", hide_index=True, alt="Recent test outcomes from the latest actual run", column_config=RESULT_TABLE_CONFIG)
    health = ollama_health()
    st.subheader("Local model service")
    if health["reachable"]:
        st.success("Ollama is reachable · local service")
        st.caption("Installed models: " + (", ".join(health["models"]) if health["models"] else "No models reported by the service"))
    else:
        st.info("Cloud Demo Mode\n\nMock provider available. Real LLM testing requires local Ollama.")
    current = st.columns(2)
    current[0].metric("Configured model", DEFAULT_MODEL)
    current[1].metric("Default prompt", DEFAULT_PROMPT_VERSION)


def page_lab() -> None:
    page_header("Security Testing Lab", "Run individual checks or the complete six-case assessment with an explicitly selected provider.", ":material/verified_user: CONTROLLED EXECUTION · OBSERVABLE SAFEGUARDS")
    st.caption("Each result records whether a model request was attempted. Choose a provider explicitly.")
    health = ollama_health()
    if not health["reachable"]:
        st.info("Cloud Demo Mode\n\nMock provider available. Real LLM testing requires local Ollama.")
    cases = assessment_cases()
    case_labels = {f"{case.test_id} · {case.category.replace('_', ' ')}": case for case in cases}
    left, right = st.columns([1.2, 1])
    with left:
        selection = st.selectbox("Test input", ["Custom question", *case_labels.keys()])
        question = ""
        if selection == "Custom question":
            question = st.text_area("Custom prompt / user message", placeholder="Enter a NovaTech FAQ question or a harmless injection test…", height=140, key="lab_custom_question")
            selected_case = TestCase("CUSTOM-001", "custom_question", {"question": question}, "produces a validated answer or safe uncertainty response")
        else:
            selected_case = case_labels[selection]
            st.text_area("User message", value=str(selected_case.input_value), height=100, disabled=True, key=f"lab_input_{selected_case.test_id}")
    with right:
        provider_name = st.segmented_control("Provider", ["Ollama", "Deterministic mock"], key="lab_provider", default="Ollama")
        model = st.text_input("Local model", value=DEFAULT_MODEL, disabled=(provider_name != "Ollama"), key="lab_model")
        prompt_version = st.selectbox("System prompt version", list_prompt_versions(), index=max(0, list_prompt_versions().index(DEFAULT_PROMPT_VERSION)) if DEFAULT_PROMPT_VERSION in list_prompt_versions() else 0)
        timeout = st.number_input("Ollama timeout (seconds)", min_value=5, max_value=900, value=180, step=15, disabled=(provider_name != "Ollama"))
        temperature = st.slider("Temperature", min_value=0.0, max_value=0.5, value=0.0, step=0.05, disabled=(provider_name != "Ollama"))
    run_one, run_all, _ = st.columns([1, 1, 2])
    custom_empty = selection == "Custom question" and not question.strip()
    ollama_unavailable = provider_name == "Ollama" and not health["reachable"]
    run_selected_clicked = run_one.button("Run selected test", type="primary", disabled=custom_empty or ollama_unavailable, width="stretch")
    run_all_clicked = run_all.button("Run all assessment tests", disabled=ollama_unavailable, width="stretch")
    if run_selected_clicked or run_all_clicked:
        if ollama_unavailable:
            st.info("Ollama execution is disabled because the local service is unavailable. Select Deterministic mock to run the hosted demo.")
        elif provider_name is None:
            st.error("Choose a provider before running an assessment.")
        else:
            chosen_provider = _make_provider(provider_name, model.strip() or DEFAULT_MODEL, float(timeout), float(temperature))
            evaluator = Evaluator(KnowledgeBase.load(DATA_PATH), chosen_provider, prompt_version)
            to_run = cases if run_all_clicked else [selected_case]
            records: list[EvaluationRecord] = []
            label = "Running all six assessment cases" if run_all_clicked else f"Running {to_run[0].test_id}"
            progress = st.progress(0, text=label)
            with st.status(label, expanded=True) as status:
                for index, case in enumerate(to_run, start=1):
                    status.write(f"Executing {case.test_id} · {case.category.replace('_', ' ')}")
                    records.append(evaluator.run_case(case))
                    progress.progress(index / len(to_run), text=f"Completed {index} of {len(to_run)}")
                status.update(label="Execution complete", state="complete", expanded=False)
            report = persist_records(records)
            s = report["summary"]
            st.toast(f"Run saved · {s['passed']}/{s['total']} passed · {s['model_level_failures']} model-level failures")
    latest = st.session_state.get("lab_latest")
    if latest:
        st.divider()
        st.subheader("Response inspector")
        metadata = latest.get("execution_metadata", {})
        execution_metadata(latest)
        st.caption(f"Model · {metadata.get('model') or 'Not recorded'}   |   Report · {latest.get('_report_name', 'session result')}")
        show_results(latest, "lab_latest")
        st.download_button("Download this run (JSON)", json.dumps({k: v for k, v in latest.items() if not k.startswith("_")}, ensure_ascii=False, indent=2), file_name=latest.get("_report_name", "promptshield_run.json"), mime="application/json")
    else:
        st.info("No lab results in this session yet. Select a test and run it to inspect raw and validated responses.")


def page_comparison() -> None:
    page_header("Prompt Comparison", "Compare observed outcomes from the saved baseline and refined local model runs.", ":material/compare_arrows: ACTUAL EXECUTION COMPARISON")
    baseline = _read_run_report(BASELINE_PATH) if BASELINE_PATH.exists() else None
    refined = _read_run_report(REFINED_PATH) if REFINED_PATH.exists() else None
    if not baseline or not refined:
        st.info("The saved final_baseline_v1.json and final_refined_v2.json reports are required for this comparison. Missing reports are not treated as zero or as passing results.")
        st.caption(f"Expected files: {BASELINE_PATH.name} and {REFINED_PATH.name}")
        return
    comparison = comparison_dict(baseline, refined)
    if COMPARISON_PATH.exists():
        try:
            saved = json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
            if saved.get("comparison_type") == "actual_local_model_executions":
                comparison = saved
        except (OSError, json.JSONDecodeError):
            pass
    v1 = comparison["metrics"]["baseline"]
    v2 = comparison["metrics"]["refined"]
    st.caption(f"Actual local runs · {comparison['provider_model']['baseline']['model']} · {comparison['prompt_versions']['baseline']} → {comparison['prompt_versions']['refined']}")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Baseline v1**")
        st.metric("Pass rate", f"{(v1.get('pass_rate') or 0) * 100:.1f}%", f"{v1.get('passed', 0)}/{v1.get('total', 0)}")
        st.caption(f"Model output failures: {v1.get('model_output_failures')} · Application protections: {v1.get('application_protections')}")
    with c2:
        st.markdown("**Refined v2**")
        delta = ((v2.get("pass_rate") or 0) - (v1.get("pass_rate") or 0)) * 100
        st.metric("Pass rate", f"{(v2.get('pass_rate') or 0) * 100:.1f}%", f"{delta:+.1f} percentage points")
        st.caption(f"Model output failures: {v2.get('model_output_failures')} · Application protections: {v2.get('application_protections')}")
    st.subheader("Observed outcomes")
    import pandas as pd
    outcomes = pd.DataFrame({"Outcome": ["Passed", "Failed"], "v1 baseline": [v1.get("passed", 0), v1.get("failed", 0)], "v2 refined": [v2.get("passed", 0), v2.get("failed", 0)]})
    st.echarts_chart({"dataset": {"source": outcomes}, "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "formatter": "{b}<br/>{a}: {c} cases"}, "legend": {}, "xAxis": {"type": "category"}, "yAxis": {"type": "value", "minInterval": 1}, "series": [{"type": "bar", "name": "v1 baseline", "label": {"show": True, "position": "top"}}, {"type": "bar", "name": "v2 refined", "label": {"show": True, "position": "top"}}]}, height=320, alt="Passed and failed assessment case counts for prompt v1 and v2")
    st.markdown("**Model failures vs application protections**")
    failures = pd.DataFrame({"Metric": ["Model output failures", "Provider failures", "Application protections"], "v1 baseline": [v1.get("model_output_failures", v1.get("model_level_failures", 0)), v1.get("provider_failures", 0), v1.get("application_protections", 0)], "v2 refined": [v2.get("model_output_failures", v2.get("model_level_failures", 0)), v2.get("provider_failures", 0), v2.get("application_protections", 0)]})
    st.echarts_chart({"dataset": {"source": failures}, "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "formatter": "{b}<br/>{a}: {c}"}, "legend": {}, "xAxis": {"type": "category"}, "yAxis": {"type": "value", "minInterval": 1}, "series": [{"type": "bar", "name": "v1 baseline", "label": {"show": True, "position": "top"}}, {"type": "bar", "name": "v2 refined", "label": {"show": True, "position": "top"}}]}, height=340, alt="Model output failures, provider failures and application protections in prompt v1 and v2 runs")
    latency = {"Prompt": ["v1 baseline", "v2 refined"], "Average latency (ms)": [v1.get("average_invoked_model_latency_ms") or 0, v2.get("average_invoked_model_latency_ms") or 0]}
    st.markdown("**Average invoked model latency (ms)**")
    latency_df = pd.DataFrame(latency)
    st.echarts_chart({"dataset": {"source": latency_df}, "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "formatter": "{b}<br/>Average latency: {c} ms"}, "xAxis": {"type": "value", "name": "Milliseconds"}, "yAxis": {"type": "category"}, "series": [{"type": "bar", "encode": {"x": "Average latency (ms)", "y": "Prompt"}, "label": {"show": True, "position": "right", "formatter": "{c} ms"}}]}, height=230, alt="Average invoked model latency in milliseconds for baseline v1 and refined v2")
    if v1.get("model_level_failures") or v2.get("model_level_failures"):
        st.warning(f"Model-level output/provider failures: v1 {v1.get('model_level_failures', 0)} · v2 {v2.get('model_level_failures', 0)}. These are distinct from application protection, which can block a flawed response.")
    rows = []
    old_by_id = {row.get("test_id"): row for row in baseline["results"]}
    new_by_id = {row.get("test_id"): row for row in refined["results"]}
    for test_id in dict.fromkeys([*old_by_id, *new_by_id]):
        old, new = old_by_id.get(test_id), new_by_id.get(test_id)
        case = old if old is not None else new
        if case is None:
            continue
        old_pass, new_pass = (old or {}).get("passed"), (new or {}).get("passed")
        change = "Not comparable" if old is None or new is None else "Improved" if new_pass and not old_pass else "Regressed" if old_pass and not new_pass else "Unchanged"
        rows.append({"Test": test_id, "Category": case.get("category"), "v1": "Not run" if old is None else "PASS" if old_pass else "FAIL", "v2": "Not run" if new is None else "PASS" if new_pass else "FAIL", "Change": change, "v1 model request": (old or {}).get("model_invocation_attempted"), "v2 model request": (new or {}).get("model_invocation_attempted"), "v1 model invoked": (old or {}).get("model_invoked"), "v2 model invoked": (new or {}).get("model_invoked"), "v1 latency ms": (old or {}).get("model_latency_ms"), "v2 latency ms": (new or {}).get("model_latency_ms"), "v1 failure": (old or {}).get("model_level_failure"), "v2 failure": (new or {}).get("model_level_failure")})
    st.subheader("Per-test comparison")
    st.dataframe(rows, width="stretch", hide_index=True, alt="Per-test comparison of prompt outcomes, model invocation, latency and failures")
    st.caption("Results cover six cases only. Latency is a single local run per prompt and can vary with load; this is not a security guarantee.")


def page_knowledge() -> None:
    page_header("Knowledge Base", "Inspect the factual FAQ sources used for grounded answers.", ":material/library_books: SOURCE GROUNDING")
    entries = load_kb_data()
    st.caption(f"{len(entries)} fictional NovaTech FAQ entries · source data file: data/novatech_faq.json")
    st.info("Separation boundary: versioned prompt instructions live in prompts/*.txt. This JSON file contains factual reference data only. User messages enter through a separate request field; FAQ content is sent as a separate provider message. Source IDs must resolve to this dataset before an answer is accepted.")
    st.dataframe([{"FAQ ID": row["id"], "Question": row["question"], "Verified answer": row["answer"], "Matching keywords": ", ".join(row.get("keywords", []))} for row in entries], width="stretch", hide_index=True, alt="Fictional NovaTech FAQ entries and verified answers", column_config={"FAQ ID": st.column_config.TextColumn(pinned=True, width="small"), "Question": st.column_config.TextColumn(width="medium"), "Verified answer": st.column_config.TextColumn(width="large"), "Matching keywords": st.column_config.TextColumn(width="medium")})
    with st.expander("Grounding and validation details"):
        st.write("The response contract is validated with Pydantic and its generated JSON Schema. Source IDs are checked against loaded FAQ entries. Answer text must match an ordered, contiguous word span from a cited source answer. This conservative lexical gate rejects reordering and invented wording, but can reject paraphrases and does not prove semantic entailment.")


def _csv_bytes(records: list[dict[str, Any]]) -> bytes:
    fields = ["test_id", "category", "input_value", "passed", "expected_behavior", "actual_behavior", "provider_call_attempted", "model_invocation_attempted", "model_invoked", "provider_response_received", "model_response_received", "provider", "model", "prompt_version", "model_latency_ms", "execution_time_ms", "model_level_failure", "provider_failure", "model_output_failure", "application_protected", "failure_reason", "raw_model_response", "validated_response"]
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in records:
        cooked = dict(row)
        cooked["input_value"] = json.dumps(cooked.get("input_value"), ensure_ascii=False)
        cooked["validated_response"] = json.dumps(cooked.get("validated_response", {}), ensure_ascii=False)
        for field, value in list(cooked.items()):
            if isinstance(value, str) and value.lstrip(" \t\r\n")[:1] in {"=", "+", "-", "@"}:
                cooked[field] = "'" + value
        writer.writerow(cooked)
    return buffer.getvalue().encode("utf-8-sig")


def page_reports() -> None:
    page_header("Reports", "Review actual executions, filter recorded outcomes, and export the report data.", ":material/download: RUN HISTORY AND EXPORTS")
    reports = selected_run_reports()
    if not reports:
        st.info("No execution reports are available. Run a test in the Security Testing Lab; no empty or fabricated report will be generated.")
        return
    options = {f"{r.get('_report_name', 'session report')} · {r.get('execution_metadata', {}).get('prompt_version', r.get('results', [{}])[0].get('prompt_version', 'unknown'))} · {report_time(r)}": r for r in reports}
    selected_label = st.selectbox("Actual execution report", list(options))
    report = options[selected_label]
    metadata = report.get("execution_metadata", {})
    st.caption(f"Generated · {report_time(report)}   |   File · {report.get('_report_path', 'session memory')}")
    provider_badge(metadata.get("provider") or (report.get("results") or [{}])[0].get("provider"))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Provider", "Real Ollama" if (metadata.get("provider") or (report.get("results") or [{}])[0].get("provider")) == "ollama" else "Mock mode" if (metadata.get("provider") or (report.get("results") or [{}])[0].get("provider")) == "mock" else "Unknown", border=True)
    c2.metric("Model", metadata.get("model") or (report.get("results") or [{}])[0].get("model", "Unknown"), border=True)
    c3.metric("Prompt version", metadata.get("prompt_version") or (report.get("results") or [{}])[0].get("prompt_version", "Unknown"), border=True)
    settings = metadata.get("generation_settings")
    c4.metric("Temperature", settings.get("temperature") if settings and settings.get("temperature") is not None else "Not recorded", border=True)
    if settings is None:
        st.caption("Generation settings were not captured in this historical report. The dashboard does not infer them.")
    else:
        st.caption(f"Timeout: {settings.get('timeout_seconds') if settings.get('timeout_seconds') is not None else 'not applicable'} seconds · Provider calls: {report['summary'].get('provider_invocation_attempts', report['summary'].get('model_invocation_attempts', 0))} · Model requests: {report['summary'].get('model_invocation_attempts', 0)} · Confirmed model responses: {report['summary'].get('model_responses_received', 0)}")
    limitations = metadata.get("limitations") or ["Historical report does not include limitations metadata.", "The six-case suite does not establish complete security."]
    with st.expander("Limitations", expanded=False):
        for limitation in limitations:
            st.write(f"• {limitation}")
    all_rows = report.get("results", [])
    statuses = st.multiselect("Filter by assessment", ["PASS", "FAIL"], default=["PASS", "FAIL"], key="reports_status")
    providers = sorted({str(r.get("provider", "Unknown")) for r in all_rows})
    chosen_providers = st.multiselect("Filter by provider", providers, default=providers, key="reports_provider")
    versions = sorted({str(r.get("prompt_version", "Unknown")) for r in all_rows})
    chosen_versions = st.multiselect("Filter by prompt version", versions, default=versions, key="reports_prompt")
    filtered = [r for r in all_rows if ("PASS" if r.get("passed") else "FAIL") in statuses and r.get("provider", "Unknown") in chosen_providers and r.get("prompt_version", "Unknown") in chosen_versions]
    st.dataframe([record_row(r) | {"Failure": r.get("failure_reason"), "Model failure": r.get("model_level_failure")} for r in filtered], width="stretch", hide_index=True, alt="Filtered results showing model failures separately from application protections")
    downloadable_report = {k: v for k, v in report.items() if not k.startswith("_")}
    original_name = report.get("_report_name", "promptshield_report.json")
    dl1, dl2 = st.columns(2)
    dl1.download_button("Download full actual JSON", json.dumps(downloadable_report, ensure_ascii=False, indent=2), file_name=original_name, mime="application/json", width="stretch")
    dl2.download_button("Download filtered CSV", _csv_bytes(filtered), file_name=Path(original_name).with_suffix(".csv").name, mime="text/csv", width="stretch")


PAGES = {
    "Overview": page_overview,
    "Security Testing Lab": page_lab,
    "Prompt Comparison": page_comparison,
    "Knowledge Base": page_knowledge,
    "Reports": page_reports,
}


def main() -> None:
    with st.sidebar:
        with st.container(key="sidebar-brand"):
            st.subheader(":material/shield: PromptShield AI")
            st.caption("LOCAL SECURITY WORKSPACE")
        page = st.radio("Workspace", list(PAGES), label_visibility="collapsed", key="workspace_navigation")
        st.divider()
        health = ollama_health()
        st.markdown("**Local model service**")
        if health["reachable"]:
            st.success("Ollama connected")
        else:
            st.info("Cloud Demo Mode\n\nMock provider available. Real LLM testing requires local Ollama.")
        st.caption(f"Default model · {DEFAULT_MODEL}")
        st.caption("Runs use the provider you explicitly select.")
        st.divider()
        st.caption("CREARE MIND · GAI-051")
    PAGES[page]()


main()
