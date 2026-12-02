from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app import llm
from app.main import RATE_LIMIT, app, _ip_hits
from app.tools import extract_location, needs_weather


@pytest.fixture
def client():
    _ip_hits.clear()
    return TestClient(app)


def test_index_serves_html(client: TestClient):
    r = client.get("/")
    assert r.status_code == 200
    assert "Agri Bot" in r.text
    assert "AI-generated advice" in r.text


def test_message_too_long(client: TestClient):
    r = client.post("/chat", json={"message": "x" * 1001, "history": []})
    assert r.status_code == 422


def test_empty_message(client: TestClient):
    r = client.post("/chat", json={"message": "   ", "history": []})
    assert r.status_code == 422


def test_chat_success(client: TestClient):
    with patch("app.main.llm.chat", return_value="Sow after last frost.") as mock_chat:
        with patch("app.main.fetch_weather_context", return_value=None):
            r = client.post(
                "/chat",
                json={"message": "When to sow tomato?", "history": []},
            )
    assert r.status_code == 200
    assert r.json()["reply"] == "Sow after last frost."
    mock_chat.assert_called_once()


def test_gemini_rate_limit_friendly(client: TestClient):
    with patch("app.main.llm.chat", side_effect=llm.RateLimitError("limit")):
        r = client.post("/chat", json={"message": "fertilizer for wheat?", "history": []})
    assert r.status_code == 429
    assert "busy" in r.json()["error"].lower() or "wait" in r.json()["error"].lower()


def test_gemini_upstream_friendly(client: TestClient):
    with patch("app.main.llm.chat", side_effect=llm.UpstreamError("down")):
        r = client.post("/chat", json={"message": "pest on chilli?", "history": []})
    assert r.status_code == 502
    assert "try again" in r.json()["error"].lower()
    assert "traceback" not in r.text.lower()


def test_per_ip_rate_limit(client: TestClient):
    with patch("app.main.llm.chat", return_value="ok"):
        with patch("app.main.fetch_weather_context", return_value=None):
            for _ in range(RATE_LIMIT):
                assert (
                    client.post(
                        "/chat", json={"message": "ok crops?", "history": []}
                    ).status_code
                    == 200
                )
            r = client.post("/chat", json={"message": "one more?", "history": []})
    assert r.status_code == 429
    assert "wait" in r.json()["error"].lower()


def test_needs_weather_keywords():
    assert needs_weather("Should I spray tomorrow?")
    assert needs_weather("Will it rain in Pune?")
    assert not needs_weather("Best fertilizer for onion?")


def test_extract_location():
    assert extract_location("Should I spray tomorrow in Nashik?") == "Nashik"
    assert extract_location("irrigation advice at Indore today") == "Indore"
    assert extract_location("Should I spray tomorrow?") is None
