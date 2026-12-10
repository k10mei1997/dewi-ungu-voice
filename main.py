"""Dewi Ungu — Twilio Conversation Relay voice agent (Track 2, Voice-First NPC).

A caller dials a Twilio US number. Twilio answers with TwiML that connects
the call to Twilio Conversation Relay, which streams speech-to-text to this
server over a secure WebSocket and speaks our replies back with Google TTS.

Endpoints:
  GET  /            health check
  POST /twiml       returns TwiML connecting the call to Conversation Relay
  WS   /ws          Conversation Relay session (setup / prompt / interrupt)

Run locally:
  cp .env.example .env        # fill GOOGLE_API_KEY and PUBLIC_WS_URL
  pip install -r requirements.txt
  uvicorn main:app --port 8080
  # in another terminal: ngrok http 8080, then set the Twilio number's
  # voice webhook to https://<ngrok-host>/twiml

Deploy: see Dockerfile (Google Cloud Run) and README.md.

No credentials are ever committed. All secrets come from environment
variables; see .env.example.
"""

import json
import logging
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse
from google import genai
from google.genai import types

from persona import SYSTEM_PROMPT, WELCOME_GREETING

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("dewi-ungu")

app = FastAPI(title="Dewi Ungu — Twilio Voice AI")

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
# Public wss:// host of this server, e.g. wss://dewi-ungu-xxxx.a.run.app/ws
PUBLIC_WS_URL = os.environ.get("PUBLIC_WS_URL", "")
# Google TTS voice for id-ID; "id-ID-Wavenet-D" is a female voice.
TTS_VOICE = os.environ.get("TTS_VOICE", "id-ID-Wavenet-D")
TTS_LANGUAGE = os.environ.get("TTS_LANGUAGE", "id-ID")

_genai_client: genai.Client | None = None


def get_genai_client() -> genai.Client:
    global _genai_client
    if _genai_client is None:
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError("GOOGLE_API_KEY is not set")
        _genai_client = genai.Client(api_key=api_key)
    return _genai_client


def build_twiml(ws_url: str) -> str:
    """TwiML that hands the call to Conversation Relay."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<Response>\n"
        "  <Connect>\n"
        f'    <ConversationRelay url="{ws_url}" '
        f'ttsProvider="Google" voice="{TTS_VOICE}" '
        f'language="{TTS_LANGUAGE}" '
        f'welcomeGreeting="{WELCOME_GREETING}" />\n'
        "  </Connect>\n"
        "</Response>\n"
    )


@app.get("/")
async def health():
    return {"status": "ok", "agent": "Dewi Ungu"}


@app.post("/twiml")
async def twiml():
    ws_url = PUBLIC_WS_URL or "wss://YOUR-PUBLIC-HOST/ws"
    return PlainTextResponse(build_twiml(ws_url), media_type="application/xml")


@app.websocket("/ws")
async def relay_ws(websocket: WebSocket):
    await websocket.accept()
    client = get_genai_client()
    chat = client.chats.create(
        model=GEMINI_MODEL,
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
    )
    call_sid = "unknown"
    log.info("Conversation Relay session started")
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                log.warning("Ignoring non-JSON message: %s", raw[:200])
                continue

            msg_type = msg.get("type")

            if msg_type == "setup":
                call_sid = msg.get("callSid", call_sid)
                log.info("Call setup: %s", call_sid)

            elif msg_type == "prompt":
                # Caller finished speaking; "voicePrompt" holds the transcript.
                user_text = (msg.get("voicePrompt") or "").strip()
                if not user_text:
                    continue
                log.info("Caller (%s): %s", call_sid, user_text)
                try:
                    response = chat.send_message(user_text)
                    reply = (response.text or "").strip()
                except Exception:  # noqa: BLE001 - keep the call alive
                    log.exception("Gemini error on call %s", call_sid)
                    reply = (
                        "Maaf, tadi aku sempat tidak mendengar dengan jelas. "
                        "Boleh diulang sekali lagi?"
                    )
                if not reply:
                    reply = "Hmm, boleh diulang? Tadi suaranya kurang jelas."
                log.info("Dewi (%s): %s", call_sid, reply)
                await websocket.send_text(
                    json.dumps({"type": "text", "token": reply, "last": True})
                )

            elif msg_type == "interrupt":
                # Caller cut Dewi off mid-sentence; Conversation Relay stops
                # speaking automatically. We just note it and wait for the
                # next prompt.
                log.info("Caller interrupted Dewi (%s)", call_sid)

            elif msg_type == "dtmf":
                log.info("DTMF %s on call %s", msg.get("digits"), call_sid)

            else:
                log.debug("Unhandled Relay message type: %s", msg_type)
    except WebSocketDisconnect:
        log.info("Conversation Relay session ended: %s", call_sid)
    except Exception:  # noqa: BLE001 - log and close cleanly
        log.exception("WebSocket error on call %s", call_sid)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
