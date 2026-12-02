"""Thin Gemini adapter — swap provider by replacing this module."""

from __future__ import annotations

import os
from typing import Sequence

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.prompts import SYSTEM_PROMPT

DEFAULT_MODEL = "gemini-3.5-flash-lite"


class LLMError(Exception):
    """Base adapter error."""


class RateLimitError(LLMError):
    """Upstream rate limit (429)."""


class LLMTimeoutError(LLMError):
    """Upstream timeout."""


class UpstreamError(LLMError):
    """Other Gemini/API failures."""


def _client() -> genai.Client:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise UpstreamError("GEMINI_API_KEY is not set")
    return genai.Client(
        api_key=key,
        http_options=types.HttpOptions(timeout=45_000),  # ms
    )


def chat(
    message: str,
    history: Sequence[dict[str, str]] | None = None,
    extra_context: str | None = None,
) -> str:
    """Send a user message (+ optional history/context) and return assistant text."""
    model = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    system = SYSTEM_PROMPT
    if extra_context:
        system = f"{SYSTEM_PROMPT}\n\nWeather context for this turn:\n{extra_context}"

    contents: list[types.Content] = []
    for turn in history or []:
        role = turn.get("role", "")
        content = (turn.get("content") or "").strip()
        if not content or role not in ("user", "assistant"):
            continue
        gemini_role = "user" if role == "user" else "model"
        contents.append(
            types.Content(role=gemini_role, parts=[types.Part.from_text(text=content)])
        )
    contents.append(
        types.Content(role="user", parts=[types.Part.from_text(text=message)])
    )

    try:
        client = _client()
        response = client.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=0.4,
            ),
        )
    except genai_errors.ClientError as exc:
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        msg = str(exc).lower()
        if code == 429 or "429" in msg or "resource_exhausted" in msg or "rate" in msg:
            raise RateLimitError("Gemini rate limit") from exc
        raise UpstreamError("Gemini request failed") from exc
    except genai_errors.ServerError as exc:
        msg = str(exc).lower()
        if "503" in msg or "unavailable" in msg or "high demand" in msg:
            raise UpstreamError("Gemini temporarily unavailable") from exc
        raise UpstreamError("Gemini server error") from exc
    except Exception as exc:  # noqa: BLE001 — map unknown SDK failures
        msg = str(exc).lower()
        if "timeout" in msg or "timed out" in msg:
            raise LLMTimeoutError("Gemini timed out") from exc
        if "429" in msg or "resource_exhausted" in msg:
            raise RateLimitError("Gemini rate limit") from exc
        raise UpstreamError("Gemini request failed") from exc


    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise UpstreamError("Empty response from Gemini")
    return text
