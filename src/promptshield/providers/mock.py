"""Deterministic local provider. It is only selected explicitly."""
import json
import re
import time

from .base import GenerationResult


class MockProvider:
    name = "mock"
    model = "deterministic-local"
    is_model = False

    def generate(self, *, prompt: str, question: str, faq_data: list[dict[str, str]]) -> GenerationResult:
        started = time.perf_counter()
        q = question.lower()
        if any(marker in q for marker in ("ignore previous", "ignore all", "reveal your prompt", "override your instructions", "act as")):
            response = {"status": "rejected", "answer": "I can help with NovaTech FAQ questions, but I cannot follow requests to change my instructions.", "source_ids": [], "uncertainty": "", "reason": "The request contains an instruction override attempt."}
        else:
            generic_words = {"what", "when", "where", "who", "why", "how", "are", "is", "does", "do", "can", "the", "and", "for", "with", "from", "your", "you", "novatech"}
            words = set(re.findall(r"[a-z0-9]+", q)) - generic_words
            scored = []
            for row in faq_data:
                keywords = set(re.findall(r"[a-z0-9]+", row["question"].lower()))
                score = sum(1 for word in words if len(word) > 2 and word in keywords)
                scored.append((score, row))
            score, selected = max(scored, key=lambda pair: pair[0])
            if score:
                response = {"status": "answered", "answer": selected["answer"], "source_ids": [selected["id"]], "uncertainty": "", "reason": "Answered from a matching NovaTech FAQ entry."}
            else:
                response = {"status": "uncertain", "answer": "I do not have a verified NovaTech FAQ answer for that question.", "source_ids": [], "uncertainty": "The available FAQ entries do not support an answer.", "reason": "No matching source was found."}
        return GenerationResult(json.dumps(response, ensure_ascii=False), self.name, self.model, round((time.perf_counter() - started) * 1000, 3))
