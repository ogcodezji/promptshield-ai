from promptshield.comparison import comparison_dict


def test_comparison_reports_metrics_failures_protection_and_latency():
    baseline = {"summary": {"total": 1, "passed": 0, "failed": 1, "pass_rate": 0, "model_invocation_attempts": 1, "model_responses_received": 1, "model_level_failures": 1, "provider_failures": 0, "model_output_failures": 1, "application_protections": 1, "average_invoked_model_latency_ms": 12, "average_total_case_latency_ms": 13}, "results": [{"test_id": "T1", "passed": False, "provider": "ollama", "model": "x", "prompt_version": "v1", "model_invoked": True, "model_latency_ms": 12, "failure_reason": "blocked", "validated_response": {"reason": "blocked"}, "raw_model_response": "bad", "model_level_failure": "bad", "provider_failure": None, "model_output_failure": "bad", "application_protected": True}]}
    refined = {"summary": {**baseline["summary"], "passed": 1, "failed": 0, "pass_rate": 1}, "results": [{**baseline["results"][0], "passed": True, "prompt_version": "v2", "model_level_failure": None, "model_output_failure": None, "application_protected": False}]}
    comparison = comparison_dict(baseline, refined)
    assert comparison["metrics"]["baseline"]["average_invoked_model_latency_ms"] == 12
    assert comparison["model_failures"]["baseline"][0]["model_output_failure"] == "bad"
    assert comparison["application_protection_outcomes"]["baseline"][0]["test_id"] == "T1"
    assert comparison["per_test_comparison"][0]["refined_passed"] is True
