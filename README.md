# Dewi Ungu — a voice-first NPC you can actually call

**Twilio Voice AI Hackathon — Track 2: The Voice-First NPC**

Call a phone number, and **Dewi Ungu** answers: a warm donghua character
(long silver hair, purple dress) who chats with you, tells short horror
stories, and switches between Bahasa Indonesia and English — all over a
real phone call, not a chat window.

## How it works

```
Caller (any phone) → Twilio US number → Conversation Relay
  → this server (FastAPI + WebSocket) → Google Gemini 2.5 Flash
  → reply spoken back with Google TTS (id-ID female voice)
```

- **Twilio Conversation Relay** handles speech-to-text, text-to-speech,
  and barge-in (the caller can interrupt Dewi mid-sentence and she stops).
- **Google Gemini 2.5 Flash** powers Dewi's replies, following the
  persona in [`persona.py`](persona.py): warm, gentle, a little
  mysterious — and always polite, never flirtatious.
- **Bilingual:** Dewi greets in Indonesian and English, then follows
  whichever language the caller speaks.

## What Dewi can do on a call

1. **Casual conversation** — small talk, listening, gentle encouragement.
2. **Short horror stories (~1 minute)** — Lawang Sewu, mountain climbers,
   ghosts in hallways. Her signature feature, inspired by the Indonesian
   horror-story channel CeritaMistis2D.
3. **Language switching mid-call** — Indonesian ↔ English, live.

## Run it yourself

### Prerequisites

- Python 3.10+
- A Twilio account with Conversation Relay enabled (upgraded account;
  Conversation Relay is not available on trial accounts)
- A free Google AI Studio API key: https://aistudio.google.com/apikey
- `ngrok` for local testing (or deploy to Cloud Run, below)

### Local run

```bash
cp .env.example .env   # fill GOOGLE_API_KEY and PUBLIC_WS_URL
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --port 8080
ngrok http 8080
```

Then in the Twilio Console, set your phone number's voice webhook to
`https://<your-ngrok-host>/twiml` and call the number. Dewi answers.

### Deploy (Google Cloud Run, free tier)

```bash
gcloud run deploy dewi-ungu \
  --source . \
  --region asia-southeast2 \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_API_KEY=$GOOGLE_API_KEY
```

Then set `PUBLIC_WS_URL` to `wss://<your-cloud-run-host>/ws` (redeploy
with the variable set) and point the Twilio number's voice webhook at
`https://<your-cloud-run-host>/twiml`. The server must stay live until
judging ends (16 Feb 2027), so a permanent deployment — not ngrok — is
required for the submission.

## Project structure

| File | Purpose |
|---|---|
| `main.py` | FastAPI server: `/twiml` + `/ws` Conversation Relay handler |
| `persona.py` | Dewi Ungu's system prompt and bilingual greeting |
| `requirements.txt` | Python dependencies |
| `Dockerfile` | Cloud Run deployment |
| `.env.example` | Environment variables (no secrets — copy to `.env`) |
| `ARCHITECTURE.md` | Architecture diagram and call flow |

## Configuration

| Variable | Required | Description |
|---|---|---|
| `GOOGLE_API_KEY` | Yes | Google AI Studio key for Gemini |
| `PUBLIC_WS_URL` | Yes | Public `wss://.../ws` URL of this server |
| `GEMINI_MODEL` | No | Default `gemini-2.5-flash` |
| `TTS_VOICE` | No | Default `id-ID-Wavenet-D` (female) |
| `TTS_LANGUAGE` | No | Default `id-ID` |
| `PORT` | No | Default `8080` |

Secrets are read from environment variables only. Never commit `.env`,
API keys, or Twilio credentials — see `.gitignore`.

## Built with

Twilio Conversation Relay · Twilio Voice · Google Gemini 2.5 Flash ·
Google Cloud Text-to-Speech (id-ID) · FastAPI · WebSockets ·
Google Cloud Run

## License

MIT — see [LICENSE](LICENSE).
