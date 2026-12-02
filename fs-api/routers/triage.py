import asyncio
import json
import logging
import os
from pathlib import Path
import re
import time
from typing import Any

from fastapi import APIRouter
from google import genai

from config import settings
from models import TicketPriority
from schemas import (
    TriageCategory,
    TriageMetadata,
    TriageRequest,
    TriageResponse,
    TriageResult,
)
from security.pii import mask_ticket_pii

logger = logging.getLogger("triage")

router = APIRouter(
    prefix="/api/v1",
    tags=["Triage"],
)

PROMPT_FILE_PATH = Path(__file__).resolve().parent.parent / "prompts" / "triage_v1.txt"
REQUEST_TIMEOUT_SECONDS = 10.0
MAX_RETRIES = 2

FALLBACK_TRIAGE = TriageResponse(
    category=TriageCategory.GENERAL,
    priority=TicketPriority.MEDIUM,
    explanation="AI unavailable; manual triage required.",
    suggested_reply=(
        "Thank you for reaching out to IT Support. We have received your ticket and "
        "our team is reviewing it. We appreciate your patience and will follow up shortly."
    ),
)


def load_prompt_template() -> str:
    """Load the version-controlled triage prompt template from disk."""
    if PROMPT_FILE_PATH.exists():
        return PROMPT_FILE_PATH.read_text(encoding="utf-8")
    # In-memory safety fallback if file is temporarily inaccessible
    return (
        "Analyze the following support ticket and classify it.\n"
        "Category must be one of: Network, Hardware, Software, Account, General.\n"
        "Priority must be one of: low, medium, high.\n"
        "Return valid JSON with keys: category, priority, explanation, suggested_reply.\n\n"
        "Title: {title}\nDescription: {description}"
    )


def extract_and_parse_json(raw_text: str) -> dict[str, Any]:
    """Safely extract JSON from raw text, removing Markdown code fences if present."""
    text = raw_text.strip()
    # Match ```json ... ``` or ``` ... ```
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()
    else:
        # Fallback to finding outermost JSON braces
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]

    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("Expected a JSON object")
    return parsed


def _call_gemini_sync(
    api_key: str,
    model_name: str,
    prompt: str,
) -> tuple[str, dict[str, int | None]]:
    """Synchronous Gemini call returning generated text and usage metadata."""
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
    )
    raw_text = getattr(response, "text", "") or ""

    usage_meta = getattr(response, "usage_metadata", None)
    usage_fields = {
        "prompt_tokens": "prompt_token_count",
        "completion_tokens": "candidates_token_count",
        "total_tokens": "total_token_count",
    }
    token_usage = {
        key: getattr(usage_meta, attr, None)
        for key, attr in usage_fields.items()
    }
    return raw_text, token_usage


def _build_triage_prompt(request_data: TriageRequest) -> str:
    """Build a PII-sanitized triage prompt from the versioned template."""
    masked_title, masked_description = mask_ticket_pii(
        request_data.title, request_data.description
    )
    template = load_prompt_template()
    placeholders = {
        "{title}": masked_title,
        "{description}": masked_description,
    }
    return re.sub(
        r"\{title\}|\{description\}",
        lambda match: placeholders[match.group(0)],
        template,
    )


def _resolve_gemini_config() -> tuple[str, str]:
    """Resolve the Gemini API key and model name from settings or environment."""
    api_key = settings.google_generative_ai_api_key or os.getenv(
        "GOOGLE_GENERATIVE_AI_API_KEY", ""
    )
    model_name = settings.gemini_model or os.getenv(
        "GEMINI_MODEL", "gemini-2.5-flash"
    )
    return api_key, model_name


async def _run_triage_with_retries(
    api_key: str,
    model_name: str,
    prompt: str,
) -> tuple[TriageResponse, str, int, dict[str, int | None]]:
    """Query Gemini with timeout/retries and return triage output plus telemetry."""
    if not api_key:
        return FALLBACK_TRIAGE, "fallback", 0, {}

    retries_used = 0
    for attempt in range(MAX_RETRIES + 1):
        try:
            raw_text, token_usage = await asyncio.wait_for(
                asyncio.to_thread(_call_gemini_sync, api_key, model_name, prompt),
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            parsed_json = extract_and_parse_json(raw_text)
            triage_output = TriageResponse.model_validate(parsed_json)
            return triage_output, "success", retries_used, token_usage
        except Exception as exc:
            if attempt < MAX_RETRIES:
                retries_used += 1
                # Short exponential backoff (e.g. 0.2s, 0.4s)
                await asyncio.sleep(0.2 * (2**attempt))
            else:
                logger.warning(
                    "Triage provider call failed after retries: %s",
                    type(exc).__name__,
                )

    return FALLBACK_TRIAGE, "fallback", retries_used, {}


@router.post(
    "/triage",
    response_model=TriageResult,
    summary="AI Ticket Triage Analysis",
    description="Sanitizes ticket PII, queries Gemini with timeout/retries, and returns structured triage recommendations.",
)
async def triage_ticket(request_data: TriageRequest) -> TriageResult:
    start_time = time.perf_counter()

    prompt = _build_triage_prompt(request_data)
    api_key, model_name = _resolve_gemini_config()
    triage_output, provider_status, retries_used, token_usage = (
        await _run_triage_with_retries(api_key, model_name, prompt)
    )

    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
    metadata = TriageMetadata(
        latency_ms=latency_ms,
        provider="google-genai",
        status=provider_status,
        retries=retries_used,
        prompt_tokens=token_usage.get("prompt_tokens"),
        completion_tokens=token_usage.get("completion_tokens"),
        total_tokens=token_usage.get("total_tokens"),
    )

    # Structured Logging without any PII, raw descriptions, or secrets
    logger.info(
        "Triage completed: status=%s, latency_ms=%.2f, retries=%d, prompt_tokens=%s, completion_tokens=%s, total_tokens=%s",
        metadata.status,
        metadata.latency_ms,
        metadata.retries,
        metadata.prompt_tokens,
        metadata.completion_tokens,
        metadata.total_tokens,
    )

    return TriageResult(
        category=triage_output.category,
        priority=triage_output.priority,
        explanation=triage_output.explanation,
        suggested_reply=triage_output.suggested_reply,
        metadata=metadata,
    )
