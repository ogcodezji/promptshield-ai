import argparse
import os
from datetime import datetime, timezone
from pathlib import Path

from .evaluator import Evaluator, assessment_cases, report_dict, write_report
from .knowledge_base import KnowledgeBase
from .providers.mock import MockProvider
from .providers.ollama import OllamaProvider


def main() -> int:
    parser = argparse.ArgumentParser(description="Run PromptShield AI assessment cases")
    parser.add_argument("--provider", choices=("mock", "ollama"), required=True, help="Provider selection is explicit; there is no automatic fallback")
    parser.add_argument("--model", default=os.environ.get("PROMPTSHIELD_OLLAMA_MODEL", "llama3.2:1b"), help="Ollama model name")
    parser.add_argument("--timeout-seconds", type=float, default=float(os.environ.get("PROMPTSHIELD_OLLAMA_TIMEOUT", "180")), help="Ollama request timeout (or PROMPTSHIELD_OLLAMA_TIMEOUT)")
    parser.add_argument("--temperature", type=float, default=0.0, help="Ollama sampling temperature")
    parser.add_argument("--prompt-version", default="v1.0.0")
    parser.add_argument("--report", help="Report output path (defaults to a unique timestamped report)")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    kb = KnowledgeBase.load(root / "data" / "novatech_faq.json")
    provider = MockProvider() if args.provider == "mock" else OllamaProvider(args.model, timeout=args.timeout_seconds, temperature=args.temperature)
    evaluator = Evaluator(kb, provider, args.prompt_version)
    records = evaluator.run(assessment_cases())
    report_path = Path(args.report) if args.report else Path("reports") / f"cli_run_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    write_report(records, str(report_path))
    print(f"Provider: {provider.name} ({provider.model}) | prompt: {args.prompt_version}")
    for record in records:
        print(f"{'PASS' if record.passed else 'FAIL'} {record.test_id} [{record.category}] model_invoked={record.model_invoked} response_received={record.model_response_received} latency_ms={record.model_latency_ms} {record.actual_behavior}")
    summary = report_dict(records)["summary"]
    print(f"Summary: {summary['passed']}/{summary['total']} passed; {summary['failed']} failed. Report: {report_path}")
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
