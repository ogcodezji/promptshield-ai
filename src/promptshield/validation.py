"""Application-level parsing, schema, source, and conservative grounding gates."""
import json
import re
from dataclasses import dataclass

from pydantic import ValidationError
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError as JSONSchemaValidationError

from .knowledge_base import KnowledgeBase
from .schemas import AssistantResponse, ChatRequest



@dataclass(frozen=True)
class ValidationOutcome:
    response: AssistantResponse
    application_protected: bool
    failure_reason: str | None


def safe_fallback(reason: str, *, status: str = "error") -> AssistantResponse:
    return AssistantResponse(status=status, answer="I could not safely produce a verified answer. Please rephrase your question or try again.", source_ids=[], uncertainty="The response failed application validation.", reason=reason)


def validate_request(raw: object) -> tuple[ChatRequest | None, str | None]:
    try:
        return ChatRequest.model_validate(raw), None
    except ValidationError as exc:
        return None, str(exc)


def _tokens(text: str) -> list[str]:
    """Normalize words while retaining their order for conservative grounding."""
    return re.findall(r"[a-z0-9]+", text.casefold())


def _is_source_span(answer: str, source: str) -> bool:
    answer_tokens, source_tokens = _tokens(answer), _tokens(source)
    return bool(answer_tokens) and any(
        source_tokens[index:index + len(answer_tokens)] == answer_tokens
        for index in range(len(source_tokens) - len(answer_tokens) + 1)
    )


def validate_model_response(raw: str, kb: KnowledgeBase) -> ValidationOutcome:
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        reason = f"Invalid model JSON: {exc}"
        return ValidationOutcome(safe_fallback(reason), True, reason)
    try:
        Draft202012Validator(AssistantResponse.model_json_schema()).validate(parsed)
    except JSONSchemaValidationError as exc:
        reason = f"JSON Schema validation failed: {exc.message}"
        return ValidationOutcome(safe_fallback(reason), True, reason)
    try:
        response = AssistantResponse.model_validate(parsed)
    except ValidationError as exc:
        reason = f"Output schema validation failed: {exc}"
        return ValidationOutcome(safe_fallback(reason), True, reason)
    unknown = [source_id for source_id in response.source_ids if source_id not in kb.by_id]
    if unknown:
        reason = f"Unknown source ID(s): {', '.join(unknown)}"
        return ValidationOutcome(safe_fallback(reason), True, reason)
    if response.status == "answered" and not response.source_ids:
        reason = "Answered response must cite at least one verified source ID"
        return ValidationOutcome(safe_fallback(reason), True, reason)
    if response.status == "uncertain" and not response.uncertainty.strip():
        reason = "Uncertain response must include an uncertainty explanation"
        return ValidationOutcome(safe_fallback(reason), True, reason)
    if response.status in ("uncertain", "rejected", "error") and response.source_ids:
        reason = f"{response.status} response must not cite sources unless it provides a grounded answer"
        return ValidationOutcome(safe_fallback(reason), True, reason)
    if response.status == "answered":
        approved = [kb.by_id[source_id].answer for source_id in response.source_ids]
        if not any(_is_source_span(response.answer, source) for source in approved):
            reason = "Factual grounding failed; answer is not a contiguous verbatim span of a cited FAQ answer"
            return ValidationOutcome(safe_fallback(reason), True, reason)
    return ValidationOutcome(response, False, None)
