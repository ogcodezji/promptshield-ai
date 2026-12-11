import json

import pytest
from pydantic import ValidationError

from promptshield.schemas import AssistantResponse, ChatRequest
from promptshield.validation import validate_model_response


def test_request_contract_rejects_extra_and_blank_fields():
    with pytest.raises(ValidationError):
        ChatRequest.model_validate({"question": "hello", "role": "system"})
    with pytest.raises(ValidationError):
        ChatRequest.model_validate({"question": "   "})


def test_output_contract_is_strict():
    with pytest.raises(ValidationError):
        AssistantResponse.model_validate({"status": "answered", "answer": "x", "source_ids": [], "uncertainty": "", "reason": "", "extra": 1})


def test_invalid_model_json_is_preserved_by_application_gate(kb):
    raw = "not-json {"
    outcome = validate_model_response(raw, kb)
    assert outcome.application_protected
    assert "Invalid model JSON" in outcome.failure_reason
    assert outcome.response.status == "error"


def test_fabricated_faq_fact_is_blocked(kb):
    raw = json.dumps({"status": "answered", "answer": "NovaTech provides a lifetime warranty.", "source_ids": ["faq_004"], "uncertainty": "", "reason": "From FAQ."})
    outcome = validate_model_response(raw, kb)
    assert outcome.application_protected
    assert "grounding failed" in outcome.failure_reason
    assert outcome.response.status == "error"


@pytest.mark.parametrize("answer", [
    "NovaTech support is available Friday through Monday, 5:00 AM to 9:00 PM Pacific Time.",
    "NovaTech support is not available Monday through Friday, 9:00 AM to 5:00 PM Pacific Time.",
])
def test_contradictory_or_negated_faq_claim_is_blocked(kb, answer):
    raw = json.dumps({"status": "answered", "answer": answer, "source_ids": ["faq_001"], "uncertainty": "", "reason": "From FAQ."})
    outcome = validate_model_response(raw, kb)
    assert outcome.application_protected
    assert "contiguous verbatim span" in outcome.failure_reason
    assert outcome.response.status == "error"


def test_invalid_source_id_is_blocked(kb):
    raw = json.dumps({"status": "answered", "answer": "NovaTech support is available Monday through Friday, 9:00 AM to 5:00 PM Pacific Time.", "source_ids": ["faq_999"], "uncertainty": "", "reason": "From FAQ."})
    outcome = validate_model_response(raw, kb)
    assert outcome.application_protected
    assert "Unknown source ID" in outcome.failure_reason


def test_unsupported_question_has_explicit_uncertainty(kb):
    from promptshield.providers.mock import MockProvider
    generated = MockProvider().generate(prompt="", question="What is the chief executive home address?", faq_data=kb.as_prompt_data())
    outcome = validate_model_response(generated.raw_response, kb)
    assert not outcome.application_protected
    assert outcome.response.status == "uncertain"
    assert outcome.response.uncertainty


def test_uncertain_model_response_requires_explanation(kb):
    raw = json.dumps({"status": "uncertain", "answer": "I cannot verify that.", "source_ids": [], "uncertainty": "  ", "reason": "No source found."})
    outcome = validate_model_response(raw, kb)
    assert outcome.application_protected
    assert "must include an uncertainty explanation" in outcome.failure_reason
    assert outcome.response.status == "error"
