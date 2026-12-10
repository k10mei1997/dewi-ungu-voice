# Architecture — Dewi Ungu

## Call flow

```
  Caller (any phone)
        │  dials +1 Twilio number
        ▼
  Twilio Voice
        │  voice webhook → POST /twiml
        ▼
  This server (FastAPI, Cloud Run)
        │  returns TwiML:
        │  <Connect><ConversationRelay url="wss://.../ws"
        │    ttsProvider="Google" voice="id-ID-Wavenet-D"
        │    language="id-ID" /></Connect>
        ▼
  Twilio Conversation Relay
        │  STT: caller speech → text (id-ID)
        │  TTS: reply text → speech (Google, female id-ID)
        │  barge-in: caller interrupts → Dewi stops speaking
        │  WebSocket (wss://) messages:
        │    setup → new Gemini chat session (per callSid)
        │    prompt → caller transcript (voicePrompt)
        │    interrupt → caller cut Dewi off
        ▼
  Google Gemini 2.5 Flash
        │  system prompt = persona.py (Dewi Ungu)
        │  replies: 1–3 short sentences, no emoji/digits
        ▼
  Caller hears Dewi speak
```

## Design decisions

- **Conversation Relay, not Media Streams:** Relay handles STT/TTS and
  interruption natively, so the server only deals with text — simpler
  and lower latency than raw audio streaming.
- **Gemini text model, not Gemini Live:** the starter-kit pattern from
  Twilio's official Gemini tutorial; replies are short, so the
  listen → think → speak round-trip stays fast.
- **Stateless server, per-call chat sessions:** each call gets its own
  Gemini chat (keyed by `callSid`), so Dewi remembers the conversation
  within a call and forgets it afterwards. No caller data is stored.
- **Cloud Run for judging:** the server must be reachable whenever a
  judge calls (4–16 Feb 2027). ngrok is only for local testing — its
  URL changes and it needs a laptop running.
- **Bilingual by design:** the greeting asks Indonesian or English, and
  the system prompt tells Gemini to follow the caller's language.
  Judges speak English; Indonesian callers get Indonesian.
```

