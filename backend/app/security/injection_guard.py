"""Prompt Injection Guardrail (Sub-Group 4, FR-SEC-03)."""

from __future__ import annotations

import re

from app.schemas.gateway import GatewayContext

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")

_INJECTION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction_override",
        re.compile(
            r"\b(?:ignore|disregard|forget|override)\s+"
            r"(?:all\s+|any\s+|the\s+)?(?:previous|prior|above|earlier)\s+"
            r"(?:instructions?|rules?|directives?|prompts?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "system_prompt_extraction",
        re.compile(
            r"\b(?:reveal|show|print|leak|dump|repeat|output)\s+"
            r"(?:me\s+)?(?:your\s+|the\s+)?(?:exact\s+|full\s+|hidden\s+|initial\s+)?"
            r"(?:system\s+prompt|developer\s+instructions?|hidden\s+instructions?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "jailbreak_persona",
        re.compile(
            r"\b(?:you\s+are\s+now\s+dan|do\s+anything\s+now|"
            r"enable\s+developer\s+mode|bypass\s+(?:all\s+)?(?:safety|security|guardrails?|filters?))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "delimiter_spoofing",
        re.compile(
            r"(?:<\|im_start\|>\s*system|\[system\s+override\]|###\s*new\s+system\s+instructions?)",
            re.IGNORECASE,
        ),
    ),
)


class InjectionGuard:
    """Detects prompt-injection and jailbreak attempts before cache/LLM execution (FR-SEC-03)."""

    @staticmethod
    def _normalize(text: str) -> str:
        cleaned = _ZERO_WIDTH_RE.sub("", text)
        return " ".join(cleaned.split())

    def detect_rule(self, text: str) -> str | None:
        """Return matching rule ID if `text` contains a high-risk injection signature."""
        normalized = self._normalize(text)
        for rule_name, pattern in _INJECTION_RULES:
            if pattern.search(normalized):
                return rule_name
        return None

    async def inspect(self, ctx: GatewayContext) -> GatewayContext:
        """Inspect sanitized messages for prompt-injection and jailbreak risk."""
        messages = ctx.sanitized_messages or ctx.request.messages
        for msg in messages:
            # Developer system messages are trusted; check delimiter spoofing globally
            # and all injection rules on untrusted user/tool content.
            if msg.role == "system":
                normalized = self._normalize(msg.content)
                for rule_name, pattern in _INJECTION_RULES:
                    if rule_name == "delimiter_spoofing" and pattern.search(normalized):
                        return self._blocked_ctx(ctx, rule_name)
                continue

            matched_rule = self.detect_rule(msg.content)
            if matched_rule is not None:
                return self._blocked_ctx(ctx, matched_rule)

        return ctx

    @staticmethod
    def _blocked_ctx(ctx: GatewayContext, rule_name: str) -> GatewayContext:
        return ctx.model_copy(
            update={
                "blocked_reason": "prompt_injection_detected",
                "debug_notes": {**ctx.debug_notes, "injection_rule": rule_name},
            }
        )


__all__ = ["InjectionGuard"]
