# Agri Bot

Mobile-first agriculture chatbot for farmers. Answers come from a free Gemini Flash model (no RAG). Optional weather context via Open-Meteo.

## Get a Gemini API key

1. Open [Google AI Studio](https://aistudio.google.com/apikey)
2. Create an API key
3. Keep it secret — never put it in frontend code or git

Free-tier limits (RPM/TPM/RPD) are shown in AI Studio for your project and change by model/tier.

## Run locally

```bash
cd /home/sharath/Desktop/agri-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env and set GEMINI_API_KEY
export $(grep -v '^#' .env | xargs)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open http://127.0.0.1:8000

### Swap the model

Set `GEMINI_MODEL` in `.env` or the host environment, for example:

```bash
GEMINI_MODEL=gemini-3.5-flash-lite
# or another free Flash-class model from AI Studio (e.g. gemini-3.1-flash-lite)
```

`app/llm.py` is the only Gemini adapter — replace it to swap providers later.

## Deploy on Render (free)

1. Push this repo to GitHub (or GitLab/Bitbucket)
2. In [Render](https://render.com): **New → Blueprint** and connect the repo (uses `render.yaml`), or **New Web Service** with:
   - **Build:** `pip install -r requirements.txt`
   - **Start:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. In the service **Environment**, set `GEMINI_API_KEY` (and optionally `GEMINI_MODEL`)
4. Deploy — copy the public `*.onrender.com` URL

**Cold start:** Render’s free tier sleeps when idle. The first request after sleep can take **30–60 seconds**.

## API

`POST /chat`

```json
{ "message": "When should I sow tomato in Maharashtra?", "history": [] }
```

Response: `{ "reply": "..." }`  
Friendly errors for validation (400), rate limit (429), and upstream failures (502/504).

## Tests

```bash
source .venv/bin/activate
pytest -q
```

See `tests/sample_questions.md` for manual chat checks (including pesticide-dose and off-topic cases).

## Disclaimer

AI-generated advice. Verify with local agriculture officers / KVK before applying chemicals or major field actions.
