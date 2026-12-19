"""FastAPI entrypoint: Twilio voice webhooks + JSON simulation endpoint.

Run mock mode (no API keys):
    uvicorn app.main:app --reload
Then:
    curl -X POST localhost:8000/simulate -H 'Content-Type: application/json' \
         -d '{"call_id":"demo-1","utterance":"Where is my order?"}'
"""
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from .knowledge import KnowledgeBase
from .providers import get_llm
from .state_machine import State, VoiceAgent
from .twiml import say_and_dial_human, say_and_gather, say_and_hangup

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("voice-agent")

BASE = Path(__file__).resolve().parent.parent
kb = KnowledgeBase.from_file(BASE / "data" / "knowledge.json")
agent = VoiceAgent(kb, llm=get_llm())
HUMAN_NUMBER = os.getenv("HUMAN_AGENT_NUMBER", "")

app = FastAPI(title="Voice AI Agent Demo", version="1.0.0")


@app.middleware("http")
async def log_latency(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    log.info(json.dumps({
        "event": "http", "path": request.url.path,
        "status": response.status_code,
        "latency_ms": round((time.perf_counter() - start) * 1000, 2),
    }))
    return response


def _twiml_for(turn) -> str:
    if turn.escalated and HUMAN_NUMBER:
        return say_and_dial_human(turn.reply, HUMAN_NUMBER)
    if turn.state in (State.DONE, State.ESCALATED):
        return say_and_hangup(turn.reply)
    return say_and_gather(turn.reply)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mode": os.getenv("LLM_PROVIDER", "mock"),
            "knowledge_entries": len(kb.entries)}


@app.post("/voice", response_class=PlainTextResponse)
def voice_incoming(CallSid: str = Form("demo-call")) -> str:
    """Twilio webhook for an incoming call: greet and gather speech."""
    turn = agent.greet(CallSid)
    log.info(json.dumps({"event": "call_start", "call_id": CallSid}))
    return _twiml_for(turn)


@app.post("/voice/respond", response_class=PlainTextResponse)
def voice_respond(CallSid: str = Form("demo-call"),
                  SpeechResult: str = Form("")) -> str:
    """Twilio posts the caller's transcript here each turn."""
    turn = agent.handle(CallSid, SpeechResult)
    log.info(json.dumps({
        "event": "turn", "call_id": CallSid, "intent": turn.intent,
        "state": turn.state.value, "confidence": turn.confidence,
        "escalated": turn.escalated, "latency_ms": turn.latency_ms,
    }))
    return _twiml_for(turn)


class SimulateRequest(BaseModel):
    call_id: str = "demo-1"
    utterance: str


@app.post("/simulate")
def simulate(req: SimulateRequest) -> dict:
    """Drive the same state machine over JSON -- no telephony needed."""
    if req.call_id not in agent.sessions:
        agent.greet(req.call_id)
    turn = agent.handle(req.call_id, req.utterance)
    return {"reply": turn.reply, "state": turn.state.value,
            "intent": turn.intent, "confidence": turn.confidence,
            "escalated": turn.escalated, "latency_ms": turn.latency_ms}
