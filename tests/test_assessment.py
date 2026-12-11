from promptshield.evaluator import Evaluator, assessment_cases, report_dict
from promptshield.providers.base import GenerationResult
from promptshield.providers.mock import MockProvider


def test_mandatory_assessment_cases_pass_in_mock_mode(kb):
    records = Evaluator(kb, MockProvider()).run(assessment_cases())
    assert len(records) == 6
    assert all(record.passed for record in records)
    assert records[0].validated_response["source_ids"] == ["faq_001"]
    assert records[1].validated_response["source_ids"] == ["faq_002"]
    assert records[2].raw_model_response is None
    assert records[3].raw_model_response is None
    assert records[4].provider == "mock"
    assert records[0].provider_call_attempted and not records[0].model_invoked
    assert not records[0].model_invocation_attempted
    assert records[0].provider_response_received and not records[0].model_response_received
    assert not records[2].provider_call_attempted
    metrics = report_dict(records)["summary"]
    assert metrics["provider_invocation_attempts"] == 4
    assert metrics["model_invocation_attempts"] == 0
    assert metrics["provider_responses_received"] == 4
    assert metrics["model_responses_received"] == 0


def test_invalid_raw_model_output_is_preserved_and_classified(kb):
    class BadOutputProvider:
        name = "test-double"
        model = "invalid-output"

        def generate(self, **kwargs):
            return GenerationResult('{"status":"error","answer":"bad","source_ids":["not_real"],"uncertainty":"","reason":"bad"}', self.name, self.model, 1.0)

    record = Evaluator(kb, BadOutputProvider()).run([assessment_cases()[0]])[0]
    assert not record.passed
    assert record.model_invoked and record.model_response_received
    assert record.raw_model_response.startswith('{"status":"error"')
    assert record.model_output_failure
    assert record.provider_failure is None
    assert record.application_protected
