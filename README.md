# Voice AI Agent Demo

A production-style voice agent you can run in **mock mode with zero API keys**:
FastAPI + Twilio voice webhooks, an explicit conversation state machine,
knowledge-base (RAG-style) lookup with confidence gating, human escalation,
and structured per-turn latency logging.

> **Honest labelling:** this is a sanitised demo built to show architecture
> and engineering practice. It contains no client code, data, or prompts.
> It mirrors the shape of production voice work I have done — a voice agent
> handling real customer calls, where I personally integrated **Avaya and
> Twilio** telephony — with the enterprise pieces replaced by clean,
> swappable interfaces.

## Architecture

```mermaid
flowchart LR
    Caller -->|phone call| Tel[Twilio / Avaya telephony]
    Tel -->|POST /voice webhook| API[FastAPI app]
    API --> SM[Conversation state machine]
    SM --> KB[Knowledge lookup<br/>confidence-gated]
    KB --> LLM[LLM phrasing<br/>mock or OpenAI]
    SM -->|low confidence / human request| Human[Human agent handoff]
    API -->|TwiML Say + Gather| Tel
    API --> Logs[Structured JSON logs<br/>intent, confidence, latency]
```

Conversation flow:

```
GREETING -> AWAITING_INTENT -> CONFIRMING -> DONE
                                  \-> ESCALATED (human handoff)
```

Escalation is a first-class path, not an afterthought: it triggers when the
caller asks for a human, when retrieval confidence falls below threshold
twice, and it can dial a real human number (`HUMAN_AGENT_NUMBER`) via TwiML
`<Dial>`.

## Quickstart (mock mode, no keys)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Try it without telephony:

```bash
# scripted call against the state machine
python scripts/simulate_call.py

# or over HTTP
curl -X POST localhost:8000/simulate -H 'Content-Type: application/json' \
  -d '{"call_id":"demo-1","utterance":"Where is my order?"}'
curl -X POST localhost:8000/simulate -H 'Content-Type: application/json' \
  -d '{"call_id":"demo-1","utterance":"Yes, thanks"}'
```

Simulate a Twilio webhook:

```bash
curl -X POST localhost:8000/voice -d 'CallSid=test-1'
curl -X POST localhost:8000/voice/respond \
  -d 'CallSid=test-1' -d 'SpeechResult=I need a refund on my bill'
```

Run the tests:

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

## Sample call flow

```
AGENT [awaiting_intent]: Hello, thanks for calling. I can help with order
  status, billing, returns, warranty, or support hours. What do you need
  help with?
CALLER: Where is my order? When will the delivery arrive?
AGENT [confirming] intent=order-status confidence=0.5 latency=0.26ms:
  Your most recent order has been shipped and is expected to arrive within
  two business days... Did that answer your question?
CALLER: Yes, thanks
AGENT [done] intent=confirmed: Great, glad that helped. Thanks for calling.
```

## How this maps to production

| Demo piece | Production equivalent |
|---|---|
| `app/twiml.py` renderer | Twilio TwiML in cloud deployments; Avaya call-control callbacks in enterprise contact centres — same state machine above both |
| `app/knowledge.py` lexical lookup | Vector-store RAG (FAISS / ChromaDB / Pinecone) behind the same `search(query) -> (entry, confidence)` interface |
| Confidence threshold + escalation | Guardrail against hallucinated answers on live calls; unresolved intents route to humans with context |
| Mock STT/TTS/LLM providers | Provider abstractions (`app/providers.py`); swap in real STT/TTS and an LLM via `.env` without touching conversation logic |
| JSON turn logs | Per-turn intent, confidence, escalation, and latency — the minimum needed to debug and evaluate a live voice agent |
| In-memory sessions | Redis-backed session store keyed by call ID for horizontal scaling |

Optional real LLM phrasing (constrained to the retrieved answer, so it
cannot invent facts): copy `.env.example` to `.env`, set
`LLM_PROVIDER=openai` and `OPENAI_API_KEY`.

## 3-minute demo video script

For reviewers who ask for a short build video:

- **0:00–0:30 — Problem & production context.** "I have shipped a voice
  agent handling real customer calls and integrated Avaya and Twilio myself.
  This demo shows that architecture in sanitised form: telephony webhook,
  state machine, grounded lookup, human escalation."
- **0:30–1:15 — Happy path.** Run `python scripts/simulate_call.py`, then
  the `/simulate` curl calls. Point at intent, confidence, and latency in
  the output.
- **1:15–2:00 — Telephony layer.** `curl -X POST localhost:8000/voice`,
  show the TwiML `<Gather>`/`<Say>` response and explain how the same flow
  sits behind Twilio or Avaya.
- **2:00–2:40 — Failure path.** Send gibberish twice and then "I want a
  human" — show clarification, then escalation instead of a hallucinated
  answer.
- **2:40–3:00 — Production mapping.** Walk the table above: RAG swap-in,
  provider abstractions, logging/evals, session scaling.

## Skills demonstrated

Python · FastAPI · Twilio voice webhooks (TwiML) · conversation state
machines · RAG-style grounded answering · confidence gating & human
escalation · provider abstraction (STT/TTS/LLM) · structured logging &
latency measurement · pytest · Docker

---

Built by [Narendra Kummari](https://github.com/devnarendrakummari) —
Agentic AI Engineer (LangGraph · Production RAG · Voice AI), Bengaluru,
remote, immediate joiner.
[LinkedIn](https://in.linkedin.com/in/narendra-kummari-ai)
