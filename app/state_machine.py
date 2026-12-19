"""Conversation state machine for the voice agent.

Flow: GREETING -> AWAITING_INTENT -> CONFIRMING -> DONE
                                     \\-> ESCALATED (human handoff)

Escalation triggers: caller asks for a human, retrieval confidence is
too low, or two consecutive turns fail to resolve. Every turn returns a
structured result so the telephony layer, tests, and logs all see the
same thing.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum

from .knowledge import KnowledgeBase, tokens
from .providers import LanguageModel, MockLLM

CONFIDENCE_THRESHOLD = 0.34
MAX_FAILURES = 2

HUMAN_WORDS = {"human", "agent", "person", "representative", "operator",
               "someone", "manager"}
YES_WORDS = {"yes", "yeah", "yep", "correct", "right", "ok", "okay", "sure",
             "thanks", "thank"}
NO_WORDS = {"no", "nope", "wrong", "not", "never"}
BYE_WORDS = {"bye", "goodbye", "done", "finished"}


class State(str, Enum):
    GREETING = "greeting"
    AWAITING_INTENT = "awaiting_intent"
    CONFIRMING = "confirming"
    DONE = "done"
    ESCALATED = "escalated"


@dataclass
class Turn:
    reply: str
    state: State
    intent: str | None = None
    confidence: float | None = None
    escalated: bool = False
    latency_ms: float = 0.0


@dataclass
class Session:
    call_id: str
    state: State = State.GREETING
    failures: int = 0
    last_topic: str | None = None
    history: list[dict] = field(default_factory=list)


class VoiceAgent:
    def __init__(self, kb: KnowledgeBase, llm: LanguageModel | None = None):
        self.kb = kb
        self.llm = llm or MockLLM()
        self.sessions: dict[str, Session] = {}

    def _session(self, call_id: str) -> Session:
        if call_id not in self.sessions:
            self.sessions[call_id] = Session(call_id=call_id)
        return self.sessions[call_id]

    def greet(self, call_id: str) -> Turn:
        s = self._session(call_id)
        s.state = State.AWAITING_INTENT
        reply = ("Hello, thanks for calling. I can help with order status, "
                 "billing, returns, warranty, or support hours. "
                 "What do you need help with?")
        s.history.append({"role": "agent", "text": reply})
        return Turn(reply=reply, state=s.state)

    def handle(self, call_id: str, utterance: str) -> Turn:
        start = time.perf_counter()
        s = self._session(call_id)
        text = (utterance or "").strip()
        words = tokens(text)
        s.history.append({"role": "caller", "text": text})

        def finish(turn: Turn) -> Turn:
            turn.latency_ms = round((time.perf_counter() - start) * 1000, 2)
            s.history.append({"role": "agent", "text": turn.reply})
            return turn

        if s.state in (State.DONE, State.ESCALATED):
            return finish(Turn("This call has ended. Goodbye.", s.state,
                               escalated=s.state is State.ESCALATED))

        if words & HUMAN_WORDS:
            s.state = State.ESCALATED
            return finish(Turn(
                "Of course. I am connecting you to a human agent now. "
                "Please stay on the line.", s.state, intent="human_handoff",
                escalated=True))

        if s.state is State.CONFIRMING:
            if words & YES_WORDS and not (words & NO_WORDS):
                s.state = State.DONE
                return finish(Turn(
                    "Great, glad that helped. Thanks for calling. Goodbye.",
                    s.state, intent="confirmed"))
            if words & BYE_WORDS:
                s.state = State.DONE
                return finish(Turn("Thanks for calling. Goodbye.", s.state,
                                   intent="goodbye"))
            # Anything else in CONFIRMING is treated as a new question.
            s.state = State.AWAITING_INTENT

        if words & BYE_WORDS:
            s.state = State.DONE
            return finish(Turn("Thanks for calling. Goodbye.", s.state,
                               intent="goodbye"))

        entry, confidence = self.kb.search(text)
        if entry is None or confidence < CONFIDENCE_THRESHOLD:
            s.failures += 1
            if s.failures >= MAX_FAILURES:
                s.state = State.ESCALATED
                return finish(Turn(
                    "I am not able to help with that confidently, so I am "
                    "connecting you to a human agent. Please stay on the "
                    "line.", s.state, intent="low_confidence_escalation",
                    confidence=confidence, escalated=True))
            s.state = State.AWAITING_INTENT
            return finish(Turn(
                "Sorry, I did not catch that. Could you rephrase? I can "
                "help with orders, billing, returns, warranty, or hours.",
                s.state, intent="clarify", confidence=confidence))

        s.failures = 0
        s.last_topic = entry.topic
        s.state = State.CONFIRMING
        answer = self.llm.phrase_answer(text, entry.answer)
        return finish(Turn(
            f"{answer} Did that answer your question?",
            s.state, intent=entry.id, confidence=confidence))
