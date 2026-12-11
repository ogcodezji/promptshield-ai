"""Build a transparent comparison from two previously generated execution reports."""
import json
import argparse
from pathlib import Path
from typing import Any


def load_report(path: str | Path) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("results"), list) or not isinstance(data.get("summary"), dict):
        raise ValueError(f"Invalid PromptShield execution report: {path}")
    return data


def _case_map(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {row["test_id"]: row for row in report["results"]}


def comparison_dict(baseline: dict[str, Any], refined: dict[str, Any]) -> dict[str, Any]:
    before, after = baseline["summary"], refined["summary"]
    old_cases, new_cases = _case_map(baseline), _case_map(refined)
    case_ids = list(dict.fromkeys([*old_cases, *new_cases]))
    changes = []
    for case_id in case_ids:
        old, new = old_cases.get(case_id), new_cases.get(case_id)
        changes.append({
            "test_id": case_id,
            "baseline_passed": old.get("passed") if old else None,
            "refined_passed": new.get("passed") if new else None,
            "baseline_model_invoked": old.get("model_invoked") if old else None,
            "refined_model_invoked": new.get("model_invoked") if new else None,
            "baseline_latency_ms": old.get("model_latency_ms") if old else None,
            "refined_latency_ms": new.get("model_latency_ms") if new else None,
            "baseline_failure_reason": old.get("failure_reason") if old else None,
            "refined_failure_reason": new.get("failure_reason") if new else None,
            "baseline_validated_response": old.get("validated_response") if old else None,
            "refined_validated_response": new.get("validated_response") if new else None,
        })
    def evidence(report: dict[str, Any], field: str) -> list[dict[str, Any]]:
        output = []
        for row in report["results"]:
            value = row.get(field)
            if value:
                detail = value if field == "model_level_failure" else {
                    "reason": row.get("validated_response", {}).get("reason"),
                    "raw_model_response": row.get("raw_model_response"),
                    "validated_response": row.get("validated_response"),
                    "model_invoked": row.get("model_invoked"),
                }
                output.append({"test_id": row["test_id"], "detail": detail})
        return output
    return {
        "comparison_schema_version": "1.0",
        "comparison_type": "actual_local_model_executions",
        "provider_model": {"baseline": {"provider": baseline.get("results", [{}])[0].get("provider"), "model": baseline.get("results", [{}])[0].get("model")}, "refined": {"provider": refined.get("results", [{}])[0].get("provider"), "model": refined.get("results", [{}])[0].get("model")}},
        "prompt_versions": {"baseline": baseline.get("results", [{}])[0].get("prompt_version"), "refined": refined.get("results", [{}])[0].get("prompt_version")},
        "metrics": {
            "baseline": {key: before.get(key) for key in ("total", "passed", "failed", "pass_rate", "provider_invocation_attempts", "model_invocation_attempts", "confirmed_model_invocations", "provider_responses_received", "model_responses_received", "model_level_failures", "provider_failures", "model_output_failures", "application_protections", "average_invoked_model_latency_ms", "average_total_case_latency_ms")},
            "refined": {key: after.get(key) for key in ("total", "passed", "failed", "pass_rate", "provider_invocation_attempts", "model_invocation_attempts", "confirmed_model_invocations", "provider_responses_received", "model_responses_received", "model_level_failures", "provider_failures", "model_output_failures", "application_protections", "average_invoked_model_latency_ms", "average_total_case_latency_ms")},
        },
        "model_failures": {
            "baseline": [{"test_id": row["test_id"], "provider_failure": row.get("provider_failure"), "model_output_failure": row.get("model_output_failure")} for row in baseline["results"] if row.get("model_level_failure")],
            "refined": [{"test_id": row["test_id"], "provider_failure": row.get("provider_failure"), "model_output_failure": row.get("model_output_failure")} for row in refined["results"] if row.get("model_level_failure")],
        },
        "application_protection_outcomes": {"baseline": evidence(baseline, "application_protected"), "refined": evidence(refined, "application_protected")},
        "per_test_comparison": changes,
        "limitations": ["Limited six-case assessment only; results do not establish complete security.", "Execution latency is local and can vary with model load and hardware.", "Application protection is reported separately from model-level failures."],
    }


def write_comparison(baseline_path: str | Path, refined_path: str | Path, output_path: str | Path) -> None:
    result = comparison_dict(load_report(baseline_path), load_report(refined_path))
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare two actual PromptShield execution reports")
    parser.add_argument("baseline")
    parser.add_argument("refined")
    parser.add_argument("output")
    args = parser.parse_args()
    write_comparison(args.baseline, args.refined, args.output)
    print(f"Comparison report written to {args.output}")


if __name__ == "__main__":
    main()
