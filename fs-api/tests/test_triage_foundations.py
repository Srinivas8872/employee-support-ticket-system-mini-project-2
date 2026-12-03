from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from models import TicketPriority
from routers.triage import (
    _call_gemini_sync,
    extract_and_parse_json,
    load_prompt_template,
)
from schemas import TriageCategory, TriageRequest, TriageResponse
from security.pii import mask_emails, mask_phone_numbers, mask_pii, mask_ticket_pii

# =============================================================================
# 1. Triage Schemas Tests
# =============================================================================

def test_valid_triage_response():
    """Valid category, priority, explanation, and suggested reply should succeed."""
    data = {
        "category": "Network",
        "priority": "high",
        "explanation": "Global VPN gateway outage prevents access to internal resources.",
        "suggested_reply": "Hello, thank you for reaching out. We are aware of the VPN gateway issue and our network engineers are investigating under High priority. We will update you shortly.",
    }
    response = TriageResponse(**data)
    assert response.category == TriageCategory.NETWORK
    assert response.priority == TicketPriority.HIGH
    assert "VPN gateway outage" in response.explanation
    assert "investigating" in response.suggested_reply


def test_triage_response_with_enum_instances():
    """TriageResponse should also accept direct enum instances."""
    response = TriageResponse(
        category=TriageCategory.HARDWARE,
        priority=TicketPriority.MEDIUM,
        explanation="Second monitor flickering intermittently.",
        suggested_reply="Hello, please try reconnecting the HDMI cable or test with another port while we schedule hardware support.",
    )
    assert response.category == TriageCategory.HARDWARE
    assert response.priority == TicketPriority.MEDIUM


def test_invalid_category_rejected():
    """Invalid category should trigger a Pydantic ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        TriageResponse(
            category="Infrastructure",
            priority="high",
            explanation="Database cluster degraded.",
            suggested_reply="We are checking the database.",
        )
    errors = str(exc_info.value)
    assert "category" in errors


def test_invalid_priority_rejected():
    """Invalid priority outside of low, medium, high should raise ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        TriageResponse(
            category="Network",
            priority="critical",  # Invalid; only low, medium, high allowed
            explanation="Network outage.",
            suggested_reply="Working on it.",
        )
    errors = str(exc_info.value)
    assert "priority" in errors


def test_empty_explanation_or_reply_rejected():
    """Empty or whitespace-only explanation or suggested reply should be rejected."""
    with pytest.raises(ValidationError):
        TriageResponse(
            category="Software",
            priority="low",
            explanation="   ",
            suggested_reply="Valid reply.",
        )

    with pytest.raises(ValidationError):
        TriageResponse(
            category="Software",
            priority="low",
            explanation="Valid explanation.",
            suggested_reply="",
        )


def test_triage_request_validation():
    """TriageRequest enforces non-empty title and accepts optional description."""
    req = TriageRequest(title="Laptop screen cracked", description="Dropped during transit.")
    assert req.title == "Laptop screen cracked"
    assert req.description == "Dropped during transit."

    # Blank title rejected
    with pytest.raises(ValidationError):
        TriageRequest(title="   ", description="Some description")


# =============================================================================
# 2. PII Masking Tests
# =============================================================================

def test_email_masking():
    """Email addresses should be masked with [EMAIL_REDACTED]."""
    text = "Please reach out to support.tech@enterprise.corp or user_123+help@service.io for updates."
    masked = mask_emails(text)
    assert "[EMAIL_REDACTED]" in masked
    assert "support.tech@enterprise.corp" not in masked
    assert "user_123+help@service.io" not in masked
    assert masked == "Please reach out to [EMAIL_REDACTED] or [EMAIL_REDACTED] for updates."


def test_phone_masking():
    """Various phone number formats should be masked with [PHONE_REDACTED]."""
    test_cases = [
        ("Call me at 555-123-4567.", "Call me at [PHONE_REDACTED]."),
        ("Toll-free: (800) 555-0199.", "Toll-free: [PHONE_REDACTED]."),
        ("International: +1-555-888-9999 urgently.", "International: [PHONE_REDACTED] urgently."),
        ("UK format: +44 7911 123456.", "UK format: [PHONE_REDACTED]."),
    ]
    for raw, expected in test_cases:
        assert mask_phone_numbers(raw) == expected


def test_combined_pii_masking():
    """mask_pii should mask both email addresses and phone numbers in text."""
    ticket_body = (
        "User Alice (alice.williams@corp.net) reported VPN failure. "
        "Direct callback number: (555) 234-5678. Extension 101."
    )
    sanitized = mask_pii(ticket_body)
    assert "[EMAIL_REDACTED]" in sanitized
    assert "[PHONE_REDACTED]" in sanitized
    assert "alice.williams@corp.net" not in sanitized
    assert "(555) 234-5678" not in sanitized


def test_text_without_pii_remains_unchanged():
    """Normal text with error codes, dates, IPs, and percentages should not be modified."""
    clean_text = (
        "Server returned HTTP 500 error code on 2026-11-30 while pinging 192.168.1.1. "
        "Memory usage reached 98% on host worker-04. Ticket #402."
    )
    result = mask_pii(clean_text)
    assert result == clean_text


def test_masking_operates_on_copies_not_mutating_original():
    """Masking functions must return fresh copies without altering original inputs."""
    original_title = "Call john.smith@company.com at 555-987-6543"
    original_desc = "Issue reported by jane@company.com"

    masked_title, masked_desc = mask_ticket_pii(original_title, original_desc)

    # Output is sanitized
    assert "[EMAIL_REDACTED]" in masked_title
    assert "[PHONE_REDACTED]" in masked_title
    assert "[EMAIL_REDACTED]" in masked_desc

    # Original references remain intact
    assert original_title == "Call john.smith@company.com at 555-987-6543"
    assert original_desc == "Issue reported by jane@company.com"


# =============================================================================
# 3. Gemini Triage Helper Functions Tests
# =============================================================================

def test_call_gemini_sync_extracts_text_and_usage_metadata():
    """_call_gemini_sync calls genai.Client and extracts text plus token usage."""
    mock_response = SimpleNamespace(
        text='{"category": "Network", "priority": "high"}',
        usage_metadata=SimpleNamespace(
            prompt_token_count=42,
            candidates_token_count=18,
            total_token_count=60,
        ),
    )
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_response

    with patch("routers.triage.genai.Client", return_value=mock_client) as mock_ctor:
        raw_text, usage = _call_gemini_sync(
            api_key="test-gemini-key",
            model_name="gemini-2.5-flash",
            prompt="Classify this ticket",
        )

    mock_ctor.assert_called_once_with(api_key="test-gemini-key")
    mock_client.models.generate_content.assert_called_once_with(
        model="gemini-2.5-flash",
        contents="Classify this ticket",
    )
    assert raw_text == '{"category": "Network", "priority": "high"}'
    assert usage == {
        "prompt_tokens": 42,
        "completion_tokens": 18,
        "total_tokens": 60,
    }


def test_call_gemini_sync_handles_missing_usage_metadata():
    """_call_gemini_sync returns None token counts when usage_metadata is absent."""
    mock_response = SimpleNamespace(text='{"category": "General"}')
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_response

    with patch("routers.triage.genai.Client", return_value=mock_client):
        raw_text, usage = _call_gemini_sync(
            api_key="test-gemini-key",
            model_name="gemini-2.5-flash",
            prompt="Classify this ticket",
        )

    assert raw_text == '{"category": "General"}'
    assert usage == {
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
    }


def test_extract_and_parse_json_plain_and_surrounded_by_text():
    """extract_and_parse_json parses plain JSON and JSON wrapped in prose."""
    plain = '{"category": "Hardware", "priority": "medium"}'
    assert extract_and_parse_json(plain) == {
        "category": "Hardware",
        "priority": "medium",
    }

    with_prose = (
        "Here is the classification result:\n"
        '{"category": "Software", "priority": "low"}\n'
        "Let me know if you need anything else."
    )
    assert extract_and_parse_json(with_prose) == {
        "category": "Software",
        "priority": "low",
    }


def test_load_prompt_template_missing_file_fallback(monkeypatch, tmp_path):
    """load_prompt_template falls back to the built-in template if file is missing."""
    missing_path = tmp_path / "does_not_exist_prompt.txt"
    monkeypatch.setattr("routers.triage.PROMPT_FILE_PATH", missing_path)

    template = load_prompt_template()

    assert "{title}" in template
    assert "{description}" in template
    assert "Network, Hardware, Software, Account, General." in template
    assert "low, medium, high." in template
