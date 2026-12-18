"""Stage-2 Intent & Entity Verification Gate (Sub-Group 2, FR-CACHE-03, NFR-02)."""

from __future__ import annotations

import logging
import re

from app.schemas.gateway import GatewayContext

logger = logging.getLogger(__name__)

_ROLE_PREFIX_RE = re.compile(r"^(?:system|user|assistant|tool):\s*", re.IGNORECASE | re.MULTILINE)
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)*\b")
_WORD_RE = re.compile(r"[a-z0-9_'-]+")
_BACKTICK_RE = re.compile(r"`([^`]+)`")
_QUOTED_RE = re.compile(r'"([^"]+)"|\'([^\']+)\'')
_REDACTED_TAG_RE = re.compile(r"\[REDACTED_[A-Z_]+\]")

_PII_MASK_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    (re.compile(r"\bts_live_[A-Za-z0-9_-]{8,}\b"), "[REDACTED_SECRET]"),
)

_NEGATION_TOKENS = frozenset(
    {
        "not",
        "no",
        "never",
        "dont",
        "doesnt",
        "didnt",
        "cant",
        "cannot",
        "wont",
        "shouldnt",
        "wouldnt",
        "couldnt",
        "isnt",
        "arent",
        "wasnt",
        "werent",
        "without",
        "neither",
        "nor",
        "except",
        "excluding",
        "avoid",
        "prevent",
        "none",
        "nothing",
    }
)

_ANTONYM_PAIRS: tuple[tuple[str, str], ...] = (
    ("enable", "disable"),
    ("enabled", "disabled"),
    ("allow", "deny"),
    ("allow", "block"),
    ("permit", "forbid"),
    ("add", "remove"),
    ("add", "delete"),
    ("create", "delete"),
    ("create", "drop"),
    ("insert", "delete"),
    ("select", "delete"),
    ("select", "update"),
    ("read", "write"),
    ("include", "exclude"),
    ("start", "stop"),
    ("encrypt", "decrypt"),
    ("encode", "decode"),
    ("compress", "decompress"),
    ("asc", "desc"),
    ("ascending", "descending"),
    ("true", "false"),
    ("yes", "no"),
    ("max", "min"),
    ("maximum", "minimum"),
    ("before", "after"),
    ("increase", "decrease"),
    ("up", "down"),
    ("public", "private"),
    ("sync", "async"),
    ("synchronous", "asynchronous"),
    ("lock", "unlock"),
    ("connect", "disconnect"),
    ("activate", "deactivate"),
    ("grant", "revoke"),
    ("upload", "download"),
    ("import", "export"),
    ("push", "pull"),
    ("show", "hide"),
    ("open", "close"),
)

_QUESTION_WORDS = frozenset({"who", "what", "when", "where", "why", "how", "which"})

_SENTENCE_STARTER_STOPWORDS = frozenset(
    {
        "what",
        "how",
        "why",
        "when",
        "where",
        "who",
        "which",
        "show",
        "explain",
        "write",
        "create",
        "generate",
        "describe",
        "list",
        "give",
        "tell",
        "compare",
        "summarize",
        "define",
        "build",
        "implement",
        "find",
        "can",
        "could",
        "would",
        "please",
        "help",
        "check",
        "is",
        "are",
        "do",
        "does",
        "in",
        "for",
        "to",
        "with",
        "using",
        "a",
        "an",
        "the",
    }
)

_FUNCTION_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "do",
        "does",
        "did",
        "can",
        "could",
        "will",
        "would",
        "should",
        "may",
        "might",
        "must",
        "i",
        "me",
        "my",
        "we",
        "our",
        "you",
        "your",
        "it",
        "its",
        "they",
        "them",
        "this",
        "that",
        "these",
        "those",
        "in",
        "on",
        "at",
        "to",
        "for",
        "of",
        "from",
        "by",
        "with",
        "as",
        "into",
        "about",
        "and",
        "or",
        "but",
        "if",
        "then",
        "so",
        "only",
        "just",
        "please",
        "show",
        "tell",
        "give",
        "explain",
        "describe",
        "help",
        "provide",
        "clarify",
        "overview",
        "briefly",
        "short",
        "simple",
        "quick",
        "example",
        "sample",
        "snippet",
        "way",
        "method",
        "approach",
        "step",
        "steps",
        "guide",
        "function",
        "code",
        "script",
        "singly",
        "two",
        "sentences",
        "sentence",
        "using",
        "via",
        "there",
        "here",
        "what",
        "how",
        "which",
    }
)

_SYNONYM_CANONICAL: dict[str, str] = {
    "build": "create",
    "implement": "create",
    "write": "create",
    "make": "create",
    "generate": "create",
    "construct": "create",
    "invert": "reverse",
    "flip": "reverse",
    "verify": "validate",
    "check": "validate",
    "inspect": "validate",
    "fast": "quick",
    "rapid": "quick",
    "latency": "speed",
    "error": "failure",
    "bug": "failure",
    "issue": "failure",
    "fault": "failure",
    "user": "account",
    "users": "account",
    "client": "account",
    "clients": "account",
    "limit": "cap",
    "quota": "cap",
    "summarize": "summary",
    "recap": "summary",
    "digest": "summary",
    "protect": "secure",
    "guard": "secure",
    "defend": "secure",
    "mask": "redact",
    "anonymize": "redact",
    "obfuscate": "redact",
    "cache": "cache",
    "caching": "cache",
    "cached": "cache",
    "lists": "list",
    "queries": "query",
    "tokens": "token",
    "keys": "key",
    "requests": "request",
    "endpoints": "endpoint",
    "databases": "database",
    "tables": "table",
    "rows": "row",
    "records": "record",
    "tickets": "ticket",
    "prompts": "prompt",
    "models": "model",
    "servers": "server",
    "containers": "container",
    "services": "service",
    "files": "file",
    "functions": "function",
    "algorithms": "algorithm",
    "indexes": "index",
    "indices": "index",
}

_MUTUALLY_EXCLUSIVE_GROUPS: tuple[frozenset[str], ...] = (
    frozenset(
        {
            "python",
            "rust",
            "go",
            "golang",
            "java",
            "javascript",
            "typescript",
            "cpp",
            "csharp",
            "ruby",
            "php",
            "kotlin",
            "swift",
        }
    ),
    frozenset(
        {
            "postgresql",
            "postgres",
            "mysql",
            "sqlite",
            "mongodb",
            "redis",
            "dynamodb",
            "cassandra",
            "elasticsearch",
            "cockroachdb",
        }
    ),
    frozenset(
        {
            "aws",
            "gcp",
            "azure",
            "cloudflare",
            "vercel",
            "heroku",
            "digitalocean",
        }
    ),
    frozenset(
        {
            "france",
            "germany",
            "spain",
            "italy",
            "japan",
            "canada",
            "brazil",
            "india",
            "china",
            "uk",
            "usa",
            "ethiopia",
            "kenya",
            "egypt",
            "nigeria",
        }
    ),
    frozenset(
        {
            "fastapi",
            "django",
            "flask",
            "express",
            "nextjs",
            "spring",
            "rails",
            "gin",
            "actix",
        }
    ),
    frozenset({"get", "post", "put", "patch", "delete"}),
)


def _strip_prefixes_and_pii(text: str) -> str:
    cleaned = _ROLE_PREFIX_RE.sub("", text).strip()
    for pat, placeholder in _PII_MASK_PATTERNS:
        cleaned = pat.sub(placeholder, cleaned)
    return cleaned


def _normalize_word(word: str) -> str:
    w = word.lower().replace("'", "")
    return _SYNONYM_CANONICAL.get(w, w)


def _extract_tokens(text: str) -> list[str]:
    without_tags = _REDACTED_TAG_RE.sub(" ", text).lower()
    return [_normalize_word(m.group(0)) for m in _WORD_RE.finditer(without_tags)]


def _extract_numbers(text: str) -> tuple[str, ...]:
    without_tags = _REDACTED_TAG_RE.sub(" ", text)
    return tuple(_NUMBER_RE.findall(without_tags))


def _extract_code_and_quoted(text: str) -> set[str]:
    items: set[str] = set()
    for m in _BACKTICK_RE.finditer(text):
        items.add(m.group(1).strip().lower())
    for m in _QUOTED_RE.finditer(text):
        val = m.group(1) if m.group(1) is not None else m.group(2)
        if val is not None:
            items.add(val.strip().lower())
    return items


def _extract_proper_entities(text: str) -> set[str]:
    """Extract mid-sentence capitalized proper nouns and acronyms."""
    without_tags = _REDACTED_TAG_RE.sub(" ", text)
    entities: set[str] = set()
    for idx, match in enumerate(re.finditer(r"\b[A-Z][A-Za-z0-9_-]*\b", without_tags)):
        token = match.group(0)
        lowered = token.lower()
        if idx == 0 and lowered in _SENTENCE_STARTER_STOPWORDS:
            continue
        if lowered in _FUNCTION_STOPWORDS:
            continue
        if (
            (token.isupper() and len(token) >= 2)
            or idx > 0
            or lowered not in _SENTENCE_STARTER_STOPWORDS
        ):
            entities.add(lowered)
    return entities


def _has_polarity_conflict(q_tokens: list[str], c_tokens: list[str]) -> bool:
    q_negs = [t for t in q_tokens if t in _NEGATION_TOKENS]
    c_negs = [t for t in c_tokens if t in _NEGATION_TOKENS]
    if len(q_negs) != len(c_negs) or set(q_negs) != set(c_negs):
        return True

    q_set = set(q_tokens)
    c_set = set(c_tokens)
    for pos, neg in _ANTONYM_PAIRS:
        q_has_pos, q_has_neg = pos in q_set, neg in q_set
        c_has_pos, c_has_neg = pos in c_set, neg in c_set
        if (q_has_pos and c_has_neg and not q_has_neg) or (
            q_has_neg and c_has_pos and not q_has_pos
        ):
            return True
    return False


def _has_exclusive_entity_conflict(q_set: set[str], c_set: set[str]) -> bool:
    for group in _MUTUALLY_EXCLUSIVE_GROUPS:
        q_hits = q_set & group
        c_hits = c_set & group
        if q_hits != c_hits and (q_hits or c_hits):
            return True
    return False


class IntentVerifier:
    """Validates logical/intent equivalence to prevent cache false positives (FR-CACHE-03, NFR-02)."""

    def __init__(self, min_content_jaccard: float = 0.45) -> None:
        self.min_content_jaccard = min_content_jaccard

    async def verify(
        self,
        ctx: GatewayContext,
        candidate_prompt: str,
        similarity_score: float,
    ) -> tuple[bool, float]:
        """Verify whether `candidate_prompt` shares the exact user intent of `ctx.prompt_text`."""
        q_clean = _strip_prefixes_and_pii(ctx.prompt_text)
        c_clean = _strip_prefixes_and_pii(candidate_prompt)

        if not q_clean or not c_clean:
            return False, similarity_score

        if q_clean.lower() == c_clean.lower():
            return True, max(float(similarity_score), 1.0)

        # 1. Numeric/version/quantity equality check
        if _extract_numbers(q_clean) != _extract_numbers(c_clean):
            return False, similarity_score

        # 2. Code / quoted literal equality check
        if _extract_code_and_quoted(q_clean) != _extract_code_and_quoted(c_clean):
            return False, similarity_score

        # 3. Proper noun / named entity equality check
        if _extract_proper_entities(q_clean) != _extract_proper_entities(c_clean):
            return False, similarity_score

        q_tokens = _extract_tokens(q_clean)
        c_tokens = _extract_tokens(c_clean)

        # 4. Negation & antonym polarity check
        if _has_polarity_conflict(q_tokens, c_tokens):
            return False, similarity_score

        q_set = set(q_tokens)
        c_set = set(c_tokens)

        # 5. Question-intent alignment (who vs when vs where vs how)
        q_wh = q_set & _QUESTION_WORDS
        c_wh = c_set & _QUESTION_WORDS
        if q_wh and c_wh and q_wh != c_wh and not (q_wh | c_wh <= {"what", "how"}):
            return False, similarity_score

        # 6. Mutually exclusive technical/geographic entity groups
        if _has_exclusive_entity_conflict(q_set, c_set):
            return False, similarity_score

        # 7. Substantive content token overlap check
        q_content = {t for t in q_set if t not in _FUNCTION_STOPWORDS and len(t) > 1}
        c_content = {t for t in c_set if t not in _FUNCTION_STOPWORDS and len(t) > 1}
        if not q_content or not c_content:
            return q_set == c_set, similarity_score

        union = q_content | c_content
        jaccard = len(q_content & c_content) / len(union)
        if jaccard < self.min_content_jaccard:
            return False, similarity_score

        blended_score = round(min(1.0, 0.7 * float(similarity_score) + 0.3 * jaccard), 4)
        return True, blended_score


__all__ = ["IntentVerifier"]
