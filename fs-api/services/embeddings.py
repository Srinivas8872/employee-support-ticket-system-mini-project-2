"""Gemini embedding service for the ticket knowledge base."""

import os

from google import genai

from config import settings
from security.pii import mask_pii

EMBEDDING_MODEL = "gemini-embedding-001"


def generate_embedding(text: str) -> list[float]:
    """Generate a PII-sanitized embedding using Gemini."""

    sanitized_text = mask_pii(text).strip()

    if not sanitized_text:
        raise ValueError("Embedding input cannot be empty.")

    api_key = settings.google_generative_ai_api_key or os.getenv(
        "GOOGLE_GENERATIVE_AI_API_KEY", ""
    )

    if not api_key:
        raise RuntimeError("Gemini API key is not configured.")

    client = genai.Client(api_key=api_key)

    response = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=sanitized_text,
    )

    embeddings = getattr(response, "embeddings", None)

    if not embeddings or not embeddings[0].values:
        raise RuntimeError("Gemini returned an empty embedding.")

    return [float(value) for value in embeddings[0].values]
