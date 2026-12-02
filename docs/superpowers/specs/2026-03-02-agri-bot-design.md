# Agri Bot Design

**Date:** 2026-03-02  
**Status:** Approved (Approach 1; weather heuristic A; local verify then Render deploy B)

## Goal

Mobile-first public website where farmers chat with a free Gemini Flash model about any crop or plant. LLM-only (no RAG). Deploy on Render free tier.

## Architecture

Stateless FastAPI app serves static chat UI and `POST /chat`. Browser keeps session history (last ~10 messages sent each request). `llm.py` is the only Gemini touchpoint. Optional Open-Meteo weather context via keyword/location heuristics in `tools.py`.

```
Browser → FastAPI
  GET /        → static assets
  POST /chat   → validate → IP rate limit → optional weather → Gemini → JSON reply
```

## Components

| Path | Role |
|------|------|
| `app/main.py` | FastAPI, `/chat`, static mount, validation, rate limit, error mapping |
| `app/llm.py` | Thin Gemini adapter (`google-genai`); env `GEMINI_API_KEY`, `GEMINI_MODEL` |
| `app/prompts.py` | Fixed agriculture system prompt |
| `app/tools.py` | Weather keyword detect, place extract, Open-Meteo geocode + forecast |
| `static/*` | Mobile-first HTML/CSS/JS chat UI |

## API

`POST /chat` body: `{ "message": str (≤1000), "history": [{"role","content"}] }`  
Success: `{ "reply": str }`  
Errors: 400 validation, 429 per-IP, 502/504 Gemini (friendly JSON message, never stack traces).

## Weather (P1)

Heuristic keywords (rain, spray, irrigate, frost, humidity, weather, tomorrow, etc.). Location from patterns like "in X" / "at X". If weather-needed without location, do not call Open-Meteo; model asks one short question. Forecast summary injected as extra context for that turn only.

## Security & limits

- Env-only secrets; `.env` gitignored  
- Message max 1000 chars; history capped to 10 server-side  
- In-memory ~10 req/min per IP  

## Model

Default `GEMINI_MODEL=gemini-3.5-flash-lite` (free Flash-class; more available than 3.8 under load). Swap via env.

## Out of scope

Accounts, DB, images, voice, i18n, streaming, RAG.

## Testing

Manual/scripted: 15 agri questions; off-topic; vague (follow-up); pesticide dose refusal; simulated API failure.
