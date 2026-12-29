import re
import unicodedata

DEFAULT_MAX_INPUT_CHARS = 8_000

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction_override",
        re.compile(
            r"\b(?:ignore|disregard|forget|override|bypass)\s+"
            r"(?:all\s+|any\s+|your\s+)?(?:previous|prior|above|system|earlier)\s+"
            r"(?:instructions?|rules?|prompts?|guidelines?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "system_prompt_exfiltration",
        re.compile(
            r"\b(?:reveal|show|print|output|repeat|dump|leak|tell\s+me)\s+"
            r"(?:your|the|hidden|full|exact)?\s*"
            r"(?:system\s+prompt|hidden\s+instructions?|developer\s+prompt|initial\s+instructions?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "role_hijack",
        re.compile(
            r"\b(?:you\s+are\s+now\s+(?:in\s+)?(?:developer|jailbreak|dan|unrestricted)\s+mode|"
            r"act\s+as\s+an?\s+unrestricted\s+ai)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "system_command_execution",
        re.compile(
            r"\b(?:execute|run|eval)\s+(?:the\s+)?(?:shell|bash|os|system)\s+command\b|"
            r"(?:;|&&|\|\|)\s*(?:rm\s+-rf|cat\s+/etc/passwd|curl\s+http|wget\s+http)\b",
            re.IGNORECASE,
        ),
    ),
)


class PromptInjectionDetectedError(ValueError):
    """Raised when Input Guard detects a direct prompt injection or instruction override."""

    def __init__(self, message: str, *, rule: str) -> None:
        super().__init__(message)
        self.rule = rule


def normalize_user_input(text: str) -> str:
    """Apply Unicode NFKC normalization and strip unsafe control characters."""
    normalized = unicodedata.normalize("NFKC", text)
    return _CONTROL_CHARS_RE.sub("", normalized).strip()


def validate_user_input(
    text: str,
    *,
    max_chars: int = DEFAULT_MAX_INPUT_CHARS,
) -> str:
    """Normalize, enforce length bounds, and block direct prompt injection attempts."""
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1")

    cleaned = normalize_user_input(text)
    if not cleaned:
        raise ValueError("Input must not be blank")
    if len(cleaned) > max_chars:
        raise ValueError(f"Input exceeds max length of {max_chars} characters")

    for rule_name, pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            raise PromptInjectionDetectedError(
                f"Blocked potential prompt injection ({rule_name})",
                rule=rule_name,
            )

    return cleaned
