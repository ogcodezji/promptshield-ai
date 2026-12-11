from pathlib import Path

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
