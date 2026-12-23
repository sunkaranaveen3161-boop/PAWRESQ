"""Groq client behaviour that doesn't need the network: rate-limit retries and citation clean-up."""
import httpx
import pytest

from app.integrations.groq_client import GroqError, GroqVisionClient, retry_after_seconds
from app.services.assistant_service import normalize_citations

LIMIT_MSG = '{"error":{"message":"Rate limit reached ... Please try again in 7.602857142s. Need more tokens?"}}'
OK = {"choices": [{"message": {"content": "A brown dog lies on a road with a cut on its left hind leg."}}]}


def test_retry_after_seconds():
    assert retry_after_seconds(httpx.Response(429, headers={"retry-after": "4"})) == 4
    assert retry_after_seconds(httpx.Response(429, text=LIMIT_MSG)) == pytest.approx(7.602857142)
    assert retry_after_seconds(httpx.Response(429, text="try again in 1m30.5s")) == pytest.approx(90.5)
    assert retry_after_seconds(httpx.Response(429, text="try again in 250ms")) == pytest.approx(0.25)
    assert retry_after_seconds(httpx.Response(429, text="slow down")) == 10.0


def _client(monkeypatch, responses, retries=2):
    calls, waits = [], []

    def fake_post(url, json, headers, timeout):
        calls.append(json)
        return responses.pop(0)

    monkeypatch.setattr(httpx, "post", fake_post)
    c = GroqVisionClient("k", "https://api.groq.com/openai/v1", "qwen/qwen3.8-27b", 5,
                         rate_limit_retries=retries, max_wait=30, sleep=waits.append)
    return c, calls, waits


def test_vision_retries_after_rate_limit(monkeypatch):
    c, calls, waits = _client(monkeypatch, [httpx.Response(429, text=LIMIT_MSG), httpx.Response(200, json=OK)])
    result = c.describe(image_url="data:image/png;base64,AAA", animal_hint="DOG")
    assert result.text.startswith("A brown dog") and not result.unclear
    assert len(calls) == 2 and waits == [pytest.approx(8.102857142)]


def test_vision_gives_up_after_retries_and_caps_wait(monkeypatch):
    limited = [httpx.Response(429, headers={"retry-after": "500"}, text="x") for _ in range(3)]
    c, calls, waits = _client(monkeypatch, limited)
    with pytest.raises(GroqError, match="429"):
        c.describe(image_url="data:image/png;base64,AAA")
    assert len(calls) == 3 and waits == [30.5, 30.5]


def test_vision_does_not_retry_other_errors(monkeypatch):
    c, calls, waits = _client(monkeypatch, [httpx.Response(400, text="bad image")])
    with pytest.raises(GroqError, match="400"):
        c.describe(image_url="data:image/png;base64,AAA")
    assert len(calls) == 1 and waits == []


def test_normalize_citations():
    assert normalize_citations("Return it to the nest【1】. Keep it warm【2†L3-L5】 [3].") == \
        "Return it to the nest[1]. Keep it warm[2] [3]."
    assert normalize_citations("No refs here.") == "No refs here."
