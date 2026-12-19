"""Minimal TwiML rendering (no Twilio SDK dependency).

Twilio calls our webhook, we answer with TwiML: <Say> speaks, <Gather>
collects speech and posts the transcript back to /voice/respond.
An Avaya deployment swaps this renderer for its own call-control
callbacks; the state machine above it does not change.
"""
from __future__ import annotations

from xml.sax.saxutils import escape


def say_and_gather(text: str, action: str = "/voice/respond") -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f'<Gather input="speech" action="{escape(action)}" method="POST" '
        'speechTimeout="auto" language="en-IN">'
        f"<Say>{escape(text)}</Say>"
        "</Gather>"
        "<Say>I did not hear anything. Goodbye.</Say>"
        "<Hangup/>"
        "</Response>"
    )


def say_and_hangup(text: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<Response><Say>{escape(text)}</Say><Hangup/></Response>"
    )


def say_and_dial_human(text: str, number: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<Response><Say>{escape(text)}</Say>"
        f"<Dial>{escape(number)}</Dial></Response>"
    )
