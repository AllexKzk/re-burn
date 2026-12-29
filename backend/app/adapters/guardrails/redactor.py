import re

_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.MULTILINE,
)
_BEARER_TOKEN_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._\-+/=]{8,}\b", re.IGNORECASE)
_API_KEY_PREFIX_RE = re.compile(
    r"\b(?:sk-(?:or-v1-|live-|test-|proj-)?[A-Za-z0-9_\-]{12,}|gh[pousr]_[A-Za-z0-9]{12,}|github_pat_[A-Za-z0-9_]{16,})\b"
)
_KV_SECRET_RE = re.compile(
    r"\b(api[_-]?key|secret|token|password|passwd)\s*([:=])\s*([^\s,;\"']{6,})",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?!\w)")


def redact_pii_and_secrets(text: str) -> str:
    """Mask API keys, tokens, private keys, emails, phones, and card numbers."""
    if not text:
        return text
    cleaned = _PRIVATE_KEY_RE.sub("[REDACTED_SECRET]", text)
    cleaned = _BEARER_TOKEN_RE.sub("Bearer [REDACTED_SECRET]", cleaned)
    cleaned = _API_KEY_PREFIX_RE.sub("[REDACTED_SECRET]", cleaned)
    cleaned = _KV_SECRET_RE.sub(r"\1\2[REDACTED_SECRET]", cleaned)
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = _CARD_RE.sub("[REDACTED_CARD]", cleaned)
    cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    return cleaned


def before_llm(text: str) -> str:
    """Sanitize text before sending it to an external/cloud LLM."""
    return redact_pii_and_secrets(text)


def before_log(text: str) -> str:
    """Sanitize text before writing it to application logs or trace spans."""
    return redact_pii_and_secrets(text)
