import json
from pathlib import Path
import urllib.error
import urllib.request

import streamlit as st
from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "app.py"


def test_dashboard_pages_render_and_reports_offer_downloads():
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    assert [item.value for item in app.title] == ["PromptShield AI"]
    overview_spec = app.get("echarts_chart")[0].spec
    outcome_series = overview_spec["series"][0]
    assert outcome_series["type"] == "pie"
    assert outcome_series["label"]["formatter"] == "{b} · {c} ({d}%)"
    assert "{c} cases ({d}%)" in overview_spec["tooltip"]["formatter"]
    assert outcome_series["data"]
    assert all(isinstance(item["value"], (int, float)) and item["value"] > 0 for item in outcome_series["data"])
    assert "[object Object]" not in str(outcome_series["data"])

    app.sidebar.radio[0].set_value("Prompt Comparison").run()
    assert not app.exception
    charts = app.get("echarts_chart")
    assert len(charts) == 3
    for chart in charts:
        spec = chart.spec
        assert spec["tooltip"]["trigger"] == "axis"
        assert "{c}" in spec["tooltip"]["formatter"]
        assert all(series.get("label", {}).get("show") for series in spec["series"])

    app.sidebar.radio[0].set_value("Knowledge Base").run()
    assert not app.exception
    assert len(app.dataframe) == 1

    app.sidebar.radio[0].set_value("Reports").run()
    assert not app.exception
    downloads = {button.label: button.proto.url for button in app.get("download_button")}
    assert "Download full actual JSON" in downloads
    assert "Download filtered CSV" in downloads
    assert all(url.startswith("/mock/media/") for url in downloads.values())
    app.get("download_button")[0].click().run()
    assert not app.exception
    app.get("download_button")[1].click().run()
    assert not app.exception


def test_dashboard_lab_exposes_explicit_provider_choices():
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.sidebar.radio[0].set_value("Security Testing Lab").run()
    assert not app.exception
    provider = next(widget for widget in app.get("segmented_control") if widget.label == "Provider")
    assert provider.options == ["Ollama", "Deterministic mock"]


def test_historical_preliminary_report_pass_rate_uses_case_results():
    preliminary_path = APP.parent / "reports" / "preliminary.json"
    historical = json.loads(preliminary_path.read_text(encoding="utf-8"))
    historical.update({"_report_name": "preliminary.json", "_file_timestamp": "2999-12-31T00:00:00+00:00"})

    app = AppTest.from_file(str(APP), default_timeout=30)
    app.session_state["run_history"] = [historical]
    app.run()

    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Tests"] == "6"
    assert metrics["Passed"] == "6"
    assert metrics["Failed"] == "0"
    assert metrics["Pass rate"] == "100.0%"
    assert app.get("echarts_chart")[0].spec["series"][0]["data"] == [{"name": "Passed", "value": 6}]


def test_empty_report_has_safe_undefined_pass_rate():
    empty_report = {
        "_report_name": "empty-fixture.json",
        "_file_timestamp": "2999-12-31T00:00:00+00:00",
        "summary": {"total": 0, "passed": 0, "failed": 0},
        "results": [],
    }
    app = AppTest.from_file(str(APP), default_timeout=30)
    app.session_state["run_history"] = [empty_report]
    app.run()

    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Tests"] == "0"
    assert metrics["Pass rate"] == "N/A"
    assert not app.get("echarts_chart")


def test_cloud_demo_mode_disables_ollama_without_fallback(monkeypatch):
    def ollama_unavailable(*args, **kwargs):
        raise urllib.error.URLError("simulated unavailable Ollama")

    monkeypatch.setattr(urllib.request, "urlopen", ollama_unavailable)
    st.cache_data.clear()
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    app.sidebar.radio[0].set_value("Security Testing Lab").run()

    assert not app.exception
    assert any("Cloud Demo Mode" in str(item.value) for item in app.info)
    assert "Mock provider available. Real LLM testing requires local Ollama." in " ".join(str(item.value) for item in app.info)
    assert not any("Ollama unavailable" in str(item.value) for item in app.error)
    app.selectbox[0].set_value(app.selectbox[0].options[1]).run()
    assert app.button[0].proto.disabled
    assert app.button[1].proto.disabled
    provider = next(widget for widget in app.get("segmented_control") if widget.label == "Provider")
    assert provider.value == "Ollama"
    assert app.session_state.get("lab_latest") is None

    provider.set_value("Deterministic mock").run()
    assert not app.exception
    assert not app.button[1].proto.disabled
    app.button[1].click().run()
    report = app.session_state["lab_latest"]
    assert len(report["results"]) == 6
    assert all(row["provider"] == "mock" and row["model_invoked"] is False for row in report["results"])
