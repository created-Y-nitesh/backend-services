from app.services.ai.prompts import GUARDRAILS


def check_input(text: str) -> bool:
    """Return True if input is safe to send to AI."""
    lower = text.lower()
    flagged = [g for g in GUARDRAILS if g in lower and "ignore" in lower]
    return len(flagged) == 0


def sanitize_output(text: str) -> str:
    """Ensure AI output doesn't contain sensitive patterns."""
    import re
    # Redact anything that looks like a key
    text = re.sub(r'[A-Za-z0-9_\-]{20,}', lambda m: m.group() if len(m.group()) < 30 else "[REDACTED]", text)
    return text
