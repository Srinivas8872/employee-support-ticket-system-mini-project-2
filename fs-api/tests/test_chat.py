import dataclasses
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

import main
from main import app


@pytest.fixture
def client():
    return TestClient(app)


def test_chat_empty_message_validation(client):
    """Empty or whitespace-only messages should be rejected by validation."""
    response = client.post("/chat", json={"message": ""})
    assert response.status_code in [400, 422]

    response_ws = client.post("/chat", json={"message": "   "})
    assert response_ws.status_code in [400, 422]


def test_chat_missing_api_key(client, monkeypatch):
    """Missing API key returns 500 Internal Server Error with sanitized detail."""
    monkeypatch.setattr(
        "main.settings",
        dataclasses.replace(main.settings, google_generative_ai_api_key=""),
    )
    monkeypatch.delenv("GOOGLE_GENERATIVE_AI_API_KEY", raising=False)

    response = client.post("/chat", json={"message": "Hello"})
    assert response.status_code == 500
    data = response.json()
    assert "Gemini API key is not configured" in data.get("detail", "")


def test_chat_streaming_success(client, monkeypatch):
    """Mocked Gemini client verifies progressive plain text chunk streaming."""
    monkeypatch.setattr(
        "main.settings",
        dataclasses.replace(
            main.settings, google_generative_ai_api_key="test-api-key"
        ),
    )

    class MockChunk:
        def __init__(self, text):
            self.text = text

    mock_client = MagicMock()
    mock_client.models.generate_content_stream.return_value = iter([
        MockChunk("Hello "),
        MockChunk("world!"),
    ])

    with patch("main.genai.Client", return_value=mock_client):
        with client.stream("POST", "/chat", json={"message": "Hello"}) as response:
            assert response.status_code == 200
            assert "text/plain" in response.headers["content-type"]
            chunks = list(response.iter_text())
            assert chunks == ["Hello ", "world!"]


def test_chat_model_not_found_falls_back_to_gemini_3_5_flash(client, monkeypatch):
    """404/NOT_FOUND on configured model retries with fallback model gemini-3.5-flash."""
    monkeypatch.setattr(
        "main.settings",
        dataclasses.replace(
            main.settings,
            google_generative_ai_api_key="test-api-key",
            gemini_model="gemini-2.5-flash",
        ),
    )

    class MockChunk:
        def __init__(self, text):
            self.text = text

    mock_client = MagicMock()
    mock_client.models.generate_content_stream.side_effect = [
        RuntimeError("404 NOT_FOUND: configured model unavailable"),
        iter([MockChunk("Fallback "), MockChunk("response!")]),
    ]

    with patch("main.genai.Client", return_value=mock_client):
        with client.stream("POST", "/chat", json={"message": "Hello"}) as response:
            assert response.status_code == 200
            assert "text/plain" in response.headers["content-type"]
            chunks = list(response.iter_text())
            assert chunks == ["Fallback ", "response!"]

    assert mock_client.models.generate_content_stream.call_count == 2
    first_call, second_call = mock_client.models.generate_content_stream.call_args_list
    assert first_call.kwargs == {"model": "gemini-2.5-flash", "contents": "Hello"}
    assert second_call.kwargs == {"model": "gemini-3.5-flash", "contents": "Hello"}


def test_chat_streaming_non_404_error_returns_sanitized_message(client, monkeypatch):
    """Non-404 Gemini failures yield the sanitized error message without leaking internals."""
    monkeypatch.setattr(
        "main.settings",
        dataclasses.replace(
            main.settings,
            google_generative_ai_api_key="test-api-key",
            gemini_model="gemini-2.5-flash",
        ),
    )

    mock_client = MagicMock()
    mock_client.models.generate_content_stream.side_effect = RuntimeError(
        "Upstream failure with internal_secret_token and C:\\sensitive\\path"
    )

    with patch("main.genai.Client", return_value=mock_client):
        with client.stream("POST", "/chat", json={"message": "Hello"}) as response:
            assert response.status_code == 200
            assert "text/plain" in response.headers["content-type"]
            body = "".join(response.iter_text())

    assert body == "\n[Error: Unable to complete streaming response]"
    assert "internal_secret_token" not in body
    assert "sensitive" not in body
    assert "Upstream failure" not in body
    mock_client.models.generate_content_stream.assert_called_once_with(
        model="gemini-2.5-flash",
        contents="Hello",
    )
