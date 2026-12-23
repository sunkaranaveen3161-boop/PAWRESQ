"""Minimal client for Groq's OpenAI-compatible chat completions API (vision and text chat).

Uses httpx directly instead of the groq SDK: one endpoint, no extra dependency, easy to fake in
tests. The API key is read from settings and never logged.
"""
import base64
import logging
import re
import time
from dataclasses import dataclass

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You describe photos sent with animal emergency reports so that rescue volunteers know what "
    "to expect. Describe only what is visible: the type of animal, its position and posture, "
    "visible wounds, blood or deformities and where on the body they are, anything trapping it, "
    "and the surroundings (road, drain, building, water). Write 1 to 3 short plain sentences.\n"
    "Rules:\n"
    "- Do not diagnose any disease or condition.\n"
    "- Do not judge how serious, severe or urgent the situation is, and do not rank it.\n"
    "- Do not give treatment or medical advice.\n"
    "- Do not guess what is not visible. Say 'appears to' when unsure.\n"
    "- If the photo is too dark, blurry or does not show an animal, reply with exactly "
    "'UNCLEAR:' followed by one short sentence saying why."
)

_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
MAX_DESCRIPTION_CHARS = 600


class GroqError(Exception):
    """Any failure talking to Groq (network, HTTP error, rate limit, bad response)."""


_TRY_AGAIN = re.compile(r"try again in (?:(\d+)m)?([\d.]+)(ms|s)", re.IGNORECASE)


def retry_after_seconds(r: httpx.Response, default: float = 10.0) -> float:
    """How long Groq asks us to wait after HTTP 429: the retry-after header, else the message text."""
    header = r.headers.get("retry-after")
    if header:
        try:
            return float(header)
        except ValueError:
            pass
    m = _TRY_AGAIN.search(r.text)
    if m:
        minutes, value, unit = m.groups()
        secs = float(value) / 1000 if unit.lower() == "ms" else float(value)
        return secs + 60 * int(minutes or 0)
    return default


@dataclass
class VisionResult:
    unclear: bool
    text: str


class GroqVisionClient:
    def __init__(self, api_key: str, base_url: str, model: str, timeout: float,
                 rate_limit_retries: int = 0, max_wait: float = 30.0, sleep=time.sleep):
        self._api_key = api_key
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._model = model
        self._timeout = timeout
        self._retries = rate_limit_retries
        self._max_wait = max_wait
        self._sleep = sleep

    def describe(self, *, image_url: str, animal_hint: str | None = None) -> VisionResult:
        """image_url: an https URL or a data: URL (base64)."""
        prompt = "Describe what is visible in this photo."
        if animal_hint:
            prompt += f" The reporter says the animal is a {animal_hint.lower()}."
        body = {
            "model": self._model,
            "temperature": 0.2,
            "max_completion_tokens": 300,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": image_url}},
                ]},
            ],
        }
        for attempt in range(self._retries + 1):
            try:
                r = httpx.post(
                    self._url,
                    json=body,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    timeout=self._timeout,
                )
            except httpx.HTTPError as e:
                raise GroqError(f"request failed: {type(e).__name__}") from e
            if r.status_code != 429 or attempt == self._retries:
                break
            wait = min(retry_after_seconds(r), self._max_wait)
            log.info("Groq rate limit; retrying photo description in %.1fs", wait)
            self._sleep(wait + 0.5)
        if r.status_code != 200:
            # Body may explain (e.g. rate limit, unknown model); never includes our key.
            raise GroqError(f"HTTP {r.status_code}: {r.text[:300]}")
        try:
            text = r.json()["choices"][0]["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise GroqError("unexpected response format") from e
        return parse_description(text)


def parse_description(raw: str) -> VisionResult:
    text = _THINK.sub("", raw).strip()
    if not text:
        raise GroqError("empty description")
    unclear = text.upper().startswith("UNCLEAR:")
    if unclear:
        text = text[len("UNCLEAR:"):].strip() or "The photo is too unclear to describe."
    text = " ".join(text.split())  # collapse whitespace / newlines
    if len(text) > MAX_DESCRIPTION_CHARS:
        text = text[: MAX_DESCRIPTION_CHARS - 1].rstrip() + "…"
    return VisionResult(unclear=unclear, text=text)


def to_data_url(data: bytes, content_type: str) -> str:
    return f"data:{content_type};base64,{base64.b64encode(data).decode('ascii')}"


def get_vision_client() -> GroqVisionClient | None:
    """None when the feature is off or no key is configured. A dependency, so tests can fake it."""
    s = get_settings()
    if not s.ai_description_active:
        return None
    return GroqVisionClient(s.GROQ_API_KEY, s.GROQ_BASE_URL, s.GROQ_VISION_MODEL, s.GROQ_TIMEOUT_SECONDS,
                            s.GROQ_VISION_RATE_LIMIT_RETRIES, s.GROQ_RATE_LIMIT_MAX_WAIT_SECONDS)


# ----------------------------------------------------------------------------- text chat


class GroqChatClient:
    """Text chat completions (the animal-care assistant)."""

    def __init__(self, api_key: str, base_url: str, model: str, timeout: float,
                 reasoning_effort: str | None = None):
        self._api_key = api_key
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._model = model
        self._timeout = timeout
        self._reasoning_effort = reasoning_effort or None

    def complete(self, system: str, user: str, max_tokens: int = 700) -> str:
        body = {
            "model": self._model,
            "temperature": 0.2,
            "max_completion_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if self._reasoning_effort:
            # Reasoning models spend completion tokens on hidden reasoning; keep it small.
            body["reasoning_effort"] = self._reasoning_effort
        try:
            r = httpx.post(self._url, json=body, headers={"Authorization": f"Bearer {self._api_key}"},
                           timeout=self._timeout)
        except httpx.HTTPError as e:
            raise GroqError(f"request failed: {type(e).__name__}") from e
        if r.status_code != 200:
            raise GroqError(f"HTTP {r.status_code}: {r.text[:300]}")
        try:
            text = r.json()["choices"][0]["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise GroqError("unexpected response format") from e
        text = _THINK.sub("", text).strip()
        if not text:
            raise GroqError("empty answer")
        return text


def get_chat_client() -> GroqChatClient | None:
    """None when no Groq key is configured: the assistant then returns the passages it found."""
    s = get_settings()
    if not s.GROQ_API_KEY:
        return None
    return GroqChatClient(s.GROQ_API_KEY, s.GROQ_BASE_URL, s.GROQ_CHAT_MODEL, s.GROQ_TIMEOUT_SECONDS,
                          s.GROQ_CHAT_REASONING_EFFORT)
