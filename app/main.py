"""FastAPI app: static chat UI + /chat."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app import llm
from app.tools import fetch_weather_context

load_dotenv(override=True)


STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
MAX_MESSAGE_LEN = 1000
MAX_HISTORY = 10
RATE_LIMIT = 10  # requests
RATE_WINDOW_SEC = 60

app = FastAPI(title="Agri Bot", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

_ip_hits: dict[str, Deque[float]] = defaultdict(deque)


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=MAX_MESSAGE_LEN)
    history: list[ChatTurn] = Field(default_factory=list)

    @field_validator("message")
    @classmethod
    def strip_message(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("message cannot be empty")
        if len(v) > MAX_MESSAGE_LEN:
            raise ValueError(f"message too long (max {MAX_MESSAGE_LEN})")
        return v


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _rate_limited(ip: str) -> bool:
    now = time.monotonic()
    q = _ip_hits[ip]
    while q and now - q[0] > RATE_WINDOW_SEC:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/chat")
def chat(body: ChatRequest, request: Request):
    ip = _client_ip(request)
    if _rate_limited(ip):
        return JSONResponse(
            status_code=429,
            content={
                "error": "Too many questions from this device. Please wait a minute and try again."
            },
        )

    history = [
        {"role": t.role, "content": t.content.strip()}
        for t in body.history[-MAX_HISTORY:]
        if t.content.strip()
    ]
    weather = fetch_weather_context(body.message)

    try:
        reply = llm.chat(body.message, history=history, extra_context=weather)
    except llm.RateLimitError:
        return JSONResponse(
            status_code=429,
            content={
                "error": "The AI is busy right now. Please wait a bit and try again."
            },
        )
    except llm.LLMTimeoutError:
        return JSONResponse(
            status_code=504,
            content={
                "error": "The AI took too long to answer. Please try again."
            },
        )
    except llm.UpstreamError as exc:
        detail = str(exc).lower()
        if "unavailable" in detail or "busy" in detail:
            body = "The AI is temporarily busy. Please try again in a minute."
        else:
            body = "Could not reach the AI service. Please try again later."
        return JSONResponse(status_code=502, content={"error": body})
    except Exception:  # noqa: BLE001
        return JSONResponse(
            status_code=502,
            content={
                "error": "Something went wrong. Please try again later."
            },
        )

    return {"reply": reply}
