"""PII Masking module for sanitizing sensitive data before LLM processing.

Provides redaction of email addresses and phone numbers on in-memory copies
of ticket text, ensuring persistent database records remain unmutated.
"""

from __future__ import annotations

import re

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:(?:\+\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?)\d{3,4}[-.\s]?\d{3,4}(?:[-.\s]?\d{1,4})?|\+\d{1,4}[-.\s]?\d{4,14})(?!\w)"
)

EMAIL_REPLACEMENT = "[EMAIL_REDACTED]"
PHONE_REPLACEMENT = "[PHONE_REDACTED]"


def mask_emails(text: str | None) -> str:
    """Mask email addresses in the provided text as [EMAIL_REDACTED].

    Operates strictly on a string copy without mutating original inputs.
    """
    if not text:
        return ""
    # str(text) creates/operates on an in-memory copy
    return EMAIL_PATTERN.sub(EMAIL_REPLACEMENT, str(text))


def mask_phone_numbers(text: str | None) -> str:
    """Mask telephone numbers in the provided text as [PHONE_REDACTED].

    Operates strictly on a string copy without mutating original inputs.
    """
    if not text:
        return ""
    return PHONE_PATTERN.sub(PHONE_REPLACEMENT, str(text))


def mask_pii(text: str | None) -> str:
    """Mask both email addresses and telephone numbers in the given text.

    Returns a new sanitized string copy.
    """
    if not text:
        return ""
    # Process email first, then phone
    return mask_phone_numbers(mask_emails(text))


def mask_ticket_pii(title: str, description: str | None = None) -> tuple[str, str]:
    """Mask PII from ticket title and description for safe LLM transmission.

    Returns a tuple of (masked_title, masked_description) as fresh copies.
    """
    masked_title = mask_pii(title)
    masked_desc = mask_pii(description) if description is not None else ""
    return masked_title, masked_desc
