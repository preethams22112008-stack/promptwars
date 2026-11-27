"""Shared async JSON-mode LLM client with structured logging and safe fallback."""

from __future__ import annotations

import logging
from typing import Optional, Tuple
import httpx

from backend.config import settings

logger = logging.getLogger(__name__)


def strip_json_fences(raw: str) -> str:
    """Remove optional Markdown code fences from LLM JSON output."""
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


async def call_gemini_json(system_prompt: str, user_payload: str) -> Tuple[Optional[str], str]:
    """Call Gemini generateContent in JSON mode using x-goog-api-key header."""
    if not settings.gemini_api_key:
        return None, ""
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    body = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_payload}]}],
        "generationConfig": {
            "temperature": 0.25,
            "response_mime_type": "application/json",
        },
    }
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": settings.gemini_api_key},
                json=body,
            )
            if resp.status_code != 200:
                logger.warning("Gemini API returned non-200 status: %s", resp.status_code)
                return None, ""
            data = resp.json()
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts and "text" in parts[0]:
                    return strip_json_fences(parts[0]["text"]), settings.gemini_model
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
        logger.warning("Gemini API call failed: %s", type(exc).__name__)
    return None, ""


async def call_openai_json(system_prompt: str, user_payload: str) -> Tuple[Optional[str], str]:
    """Call OpenAI-compatible chat completions in JSON mode."""
    if not settings.openai_api_key:
        return None, ""
    url = f"{settings.openai_base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    body = {
        "model": settings.openai_model,
        "temperature": 0.25,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_payload},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(url, headers=headers, json=body)
            if resp.status_code != 200:
                logger.warning("OpenAI API returned non-200 status: %s", resp.status_code)
                return None, ""
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return strip_json_fences(content), settings.openai_model
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
        logger.warning("OpenAI API call failed: %s", type(exc).__name__)
    return None, ""


async def generate_structured_json(
    system_prompt: str, user_payload: str
) -> Tuple[Optional[str], str, str]:
    """Try configured LLM providers in order and return (raw_json, mode, model_used)."""
    if settings.gemini_api_key:
        raw, model = await call_gemini_json(system_prompt, user_payload)
        if raw:
            return raw, "gemini_llm", model
    elif settings.openai_api_key:
        raw, model = await call_openai_json(system_prompt, user_payload)
        if raw:
            return raw, "openai_llm", model
    return None, "grounded_fallback", ""
