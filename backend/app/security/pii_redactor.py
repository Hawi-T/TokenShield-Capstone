"""PII Redaction Pre-Processor (Sub-Group 4, FR-SEC-02)."""

from __future__ import annotations

import re

from app.schemas.gateway import ChatMessage, GatewayContext

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bts_live_[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
)
_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SSN_PATTERN = re.compile(r"\b(?!000|666|9\d{2})\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")
_CC_CANDIDATE_PATTERN = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
_PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+\d{1,3}[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}\b"
)


def _passes_luhn(digits: str) -> bool:
    if not (13 <= len(digits) <= 19) or not digits.isdigit():
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _redact_credit_cards(text: str) -> tuple[str, bool]:
    found = False

    def _replace(match: re.Match[str]) -> str:
        nonlocal found
        raw = match.group(0)
        digits = re.sub(r"\D", "", raw)
        if _passes_luhn(digits):
            found = True
            return "[REDACTED_CREDIT_CARD]"
        return raw

    return _CC_CANDIDATE_PATTERN.sub(_replace, text), found


class PIIRedactor:
    """Scans and masks sensitive PII entities before caching or upstream calls (FR-SEC-02)."""

    def redact_text(self, text: str) -> tuple[str, list[str]]:
        """Mask PII and secrets deterministically, returning (masked_text, entity_types)."""
        entities: list[str] = []
        masked = text

        for secret_pat in _SECRET_PATTERNS:
            masked, count = secret_pat.subn("[REDACTED_SECRET]", masked)
            if count > 0 and "SECRET" not in entities:
                entities.append("SECRET")

        masked, cc_found = _redact_credit_cards(masked)
        if cc_found and "CREDIT_CARD" not in entities:
            entities.append("CREDIT_CARD")

        masked, ssn_count = _SSN_PATTERN.subn("[REDACTED_SSN]", masked)
        if ssn_count > 0 and "SSN" not in entities:
            entities.append("SSN")

        masked, email_count = _EMAIL_PATTERN.subn("[REDACTED_EMAIL]", masked)
        if email_count > 0 and "EMAIL" not in entities:
            entities.append("EMAIL")

        masked, phone_count = _PHONE_PATTERN.subn("[REDACTED_PHONE]", masked)
        if phone_count > 0 and "PHONE" not in entities:
            entities.append("PHONE")

        return masked, entities

    async def redact(self, ctx: GatewayContext) -> GatewayContext:
        """Return updated GatewayContext with `sanitized_messages` and `redacted_entities`."""
        source_messages = ctx.sanitized_messages or ctx.request.messages
        sanitized: list[ChatMessage] = []
        found_entities: list[str] = list(ctx.redacted_entities)

        for msg in source_messages:
            masked_content, entities = self.redact_text(msg.content)
            for entity in entities:
                if entity not in found_entities:
                    found_entities.append(entity)
            sanitized.append(
                msg.model_copy(update={"content": masked_content})
                if masked_content != msg.content
                else msg
            )

        sanitized_tuple = tuple(sanitized)
        prompt_text = "\n".join(f"{m.role}: {m.content}" for m in sanitized_tuple)
        return ctx.model_copy(
            update={
                "sanitized_messages": sanitized_tuple,
                "redacted_entities": tuple(found_entities),
                "prompt_text": prompt_text,
            }
        )


__all__ = ["PIIRedactor"]
