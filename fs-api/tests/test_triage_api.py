import asyncio
import dataclasses
import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from main import app
from routers import triage as triage_router
from schemas import TriageCategory, TicketPriority


@pytest.fixture(autouse=True)
def override_triage_settings(monkeypatch):
    """Isolate triage tests from .env API keys while preserving frozen Settings."""
    test_settings = dataclasses.replace(
        triage_router.settings,
        google_generative_ai_api_key="",
    )
    monkeypatch.setattr("routers.triage.settings", test_settings)
    # Provide a synthetic env key so existing mocked _call_gemini_sync tests stay
    # independent of .env regardless of whether GOOGLE_GENERATIVE_AI_API_KEY exists.
    monkeypatch.setenv("GOOGLE_GENERATIVE_AI_API_KEY", "test-triage-api-key")


@pytest.fixture
def client():
    return TestClient(app)


def test_triage_success_with_valid_json(client):
    """Successful Gemini response with valid JSON returns 200 with parsed triage result."""
    mock_payload = {
        "category": "Network",
        "priority": "high",
        "explanation": "Global VPN gateway failure blocks corporate access.",
        "suggested_reply": "We are investigating the VPN gateway under High priority.",
    }
    mock_usage = {
        "prompt_tokens": 120,
        "completion_tokens": 45,
        "total_tokens": 165,
    }

    with patch("routers.triage._call_gemini_sync", return_value=(json.dumps(mock_payload), mock_usage)):
        response = client.post(
            "/api/v1/triage",
            json={
                "title": "VPN gateway unreachable",
                "description": "Entire team cannot access internal servers.",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["category"] == "Network"
        assert data["priority"] == "high"
        assert "VPN gateway" in data["explanation"]
        assert data["metadata"]["status"] == "success"
        assert data["metadata"]["provider"] == "google-genai"
        assert data["metadata"]["prompt_tokens"] == 120
        assert data["metadata"]["completion_tokens"] == 45
        assert data["metadata"]["total_tokens"] == 165
        assert data["metadata"]["retries"] == 0
        assert data["metadata"]["latency_ms"] >= 0


def test_triage_handles_markdown_code_fences(client):
    """Gemini responses wrapped in Markdown JSON code fences are parsed cleanly."""
    fenced_output = """```json
{
  "category": "Software",
  "priority": "low",
  "explanation": "Minor desktop app UI bug.",
  "suggested_reply": "Please restart the application."
}
```"""
    with patch("routers.triage._call_gemini_sync", return_value=(fenced_output, {})):
        response = client.post(
            "/api/v1/triage",
            json={
                "title": "Button misaligned",
                "description": "Font size is slightly smaller in settings menu.",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["category"] == "Software"
        assert data["priority"] == "low"
        assert data["metadata"]["status"] == "success"


def test_triage_invalid_json_triggers_manual_fallback(client):
    """Malformed non-JSON output safely triggers the manual fallback response."""
    with patch("routers.triage._call_gemini_sync", return_value=("Not a valid json response at all {", {})):
        response = client.post(
            "/api/v1/triage",
            json={"title": "Printer broken", "description": "Paper jam."},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["category"] == "General"
        assert data["priority"] == "medium"
        assert "AI unavailable; manual triage required." in data["explanation"]
        assert data["metadata"]["status"] == "fallback"


def test_triage_invalid_category_triggers_manual_fallback(client):
    """Invalid category outside standard 5 categories safely triggers manual fallback."""
    invalid_category_json = json.dumps({
        "category": "KubernetesCluster",  # Not in standard 5 categories
        "priority": "high",
        "explanation": "Cluster node died.",
        "suggested_reply": "Restarting node.",
    })
    with patch("routers.triage._call_gemini_sync", return_value=(invalid_category_json, {})):
        response = client.post(
            "/api/v1/triage",
            json={"title": "Node died", "description": "Cluster unreachable"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["category"] == "General"
        assert data["priority"] == "medium"
        assert data["metadata"]["status"] == "fallback"


def test_triage_invalid_priority_triggers_manual_fallback(client):
    """Invalid priority outside low/medium/high safely triggers manual fallback."""
    invalid_priority_json = json.dumps({
        "category": "Network",
        "priority": "urgent",  # Invalid; only low, medium, high allowed
        "explanation": "Down.",
        "suggested_reply": "Checking.",
    })
    with patch("routers.triage._call_gemini_sync", return_value=(invalid_priority_json, {})):
        response = client.post(
            "/api/v1/triage",
            json={"title": "Network down", "description": "Cannot connect"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["category"] == "General"
        assert data["priority"] == "medium"
        assert data["metadata"]["status"] == "fallback"


def test_triage_timeout_triggers_manual_fallback(client):
    """Request exceeding timeout limit safely falls back to manual triage."""
    with patch("routers.triage._call_gemini_sync", side_effect=TimeoutError("Timed out")):
        with patch("routers.triage.asyncio.sleep", return_value=None):
            response = client.post(
                "/api/v1/triage",
                json={"title": "Timeout test", "description": "Testing timeout behavior"},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["category"] == "General"
            assert data["priority"] == "medium"
            assert data["metadata"]["status"] == "fallback"


def test_triage_retry_handling_recovers(client):
    """Transient error on first attempt retries and succeeds on second attempt."""
    mock_payload = {
        "category": "Account",
        "priority": "low",
        "explanation": "Password reset request.",
        "suggested_reply": "Please use the self-service portal.",
    }
    calls = []

    def flakey_gemini(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise ConnectionError("Temporary connection reset")
        return json.dumps(mock_payload), {"total_tokens": 80}

    with patch("routers.triage._call_gemini_sync", side_effect=flakey_gemini):
        with patch("routers.triage.asyncio.sleep", return_value=None):
            response = client.post(
                "/api/v1/triage",
                json={"title": "Forgot password", "description": "Need reset"},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["category"] == "Account"
            assert data["priority"] == "low"
            assert data["metadata"]["status"] == "success"
            assert data["metadata"]["retries"] == 1
            assert len(calls) == 2


def test_triage_all_retries_fail_triggers_fallback(client):
    """When all retries fail, manual fallback is returned."""
    with patch("routers.triage._call_gemini_sync", side_effect=RuntimeError("Provider outage")):
        with patch("routers.triage.asyncio.sleep", return_value=None):
            response = client.post(
                "/api/v1/triage",
                json={"title": "Outage test", "description": "All retries fail"},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["category"] == "General"
            assert data["priority"] == "medium"
            assert data["metadata"]["status"] == "fallback"
            assert data["metadata"]["retries"] == 2


def test_gemini_request_receives_masked_pii(client):
    """Verify that email addresses and phone numbers are redacted BEFORE sending to Gemini."""
    captured_prompts = []

    def spy_gemini_call(api_key, model_name, prompt):
        captured_prompts.append(prompt)
        return json.dumps({
            "category": "Account",
            "priority": "low",
            "explanation": "Account inquiry.",
            "suggested_reply": "We will assist you.",
        }), {}

    with patch("routers.triage._call_gemini_sync", side_effect=spy_gemini_call):
        response = client.post(
            "/api/v1/triage",
            json={
                "title": "Contact me at alice.smith@corp.com",
                "description": "Call my mobile +1-555-888-9999 or 555-123-4567 for details.",
            },
        )
        assert response.status_code == 200
        assert len(captured_prompts) == 1
        sent_prompt = captured_prompts[0]

        # Verify PII was redacted in prompt sent to Gemini
        assert "[EMAIL_REDACTED]" in sent_prompt
        assert "[PHONE_REDACTED]" in sent_prompt
        assert "alice.smith@corp.com" not in sent_prompt
        assert "+1-555-888-9999" not in sent_prompt
        assert "555-123-4567" not in sent_prompt


def test_original_ticket_data_not_mutated(client):
    """Confirm the incoming request payload data is not modified in-place."""
    original_input = {
        "title": "Email alice@test.com",
        "description": "Phone 555-000-1111",
    }
    with patch("routers.triage._call_gemini_sync", return_value=(json.dumps({
        "category": "General",
        "priority": "low",
        "explanation": "Routine.",
        "suggested_reply": "Ok.",
    }), {})):
        response = client.post("/api/v1/triage", json=original_input)
        assert response.status_code == 200
        # Original client input dict remains unmutated
        assert original_input["title"] == "Email alice@test.com"
        assert original_input["description"] == "Phone 555-000-1111"


def test_triage_missing_api_key_returns_fallback(client, monkeypatch):
    """Missing API key returns manual fallback immediately without calling Gemini or retrying."""
    monkeypatch.delenv("GOOGLE_GENERATIVE_AI_API_KEY", raising=False)

    with patch("routers.triage._call_gemini_sync") as mock_gemini:
        response = client.post(
            "/api/v1/triage",
            json={
                "title": "Laptop will not boot",
                "description": "Black screen after power on.",
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["category"] == triage_router.FALLBACK_TRIAGE.category.value
    assert data["priority"] == triage_router.FALLBACK_TRIAGE.priority.value
    assert data["explanation"] == triage_router.FALLBACK_TRIAGE.explanation
    assert data["suggested_reply"] == triage_router.FALLBACK_TRIAGE.suggested_reply
    assert data["metadata"]["status"] == "fallback"
    assert data["metadata"]["provider"] == "google-genai"
    assert data["metadata"]["retries"] == 0
    mock_gemini.assert_not_called()
