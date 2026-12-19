"""STT / TTS / LLM provider abstractions.

Mock providers are the default so the demo runs with zero API keys.
Set LLM_PROVIDER=openai and OPENAI_API_KEY to use a real model for
phrasing the grounded answer; telephony itself is handled by Twilio
(or Avaya in an enterprise deployment) via webhooks.
"""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Protocol


class SpeechToText(Protocol):
    def transcribe(self, audio_ref: str) -> str: ...


class TextToSpeech(Protocol):
    def synthesise(self, text: str) -> str: ...


class LanguageModel(Protocol):
    def phrase_answer(self, question: str, grounded_answer: str) -> str: ...


class MockSTT:
    """Twilio/Avaya already return transcripts on the webhook in this demo."""
    def transcribe(self, audio_ref: str) -> str:
        return audio_ref


class MockTTS:
    """TwiML <Say> performs TTS at the telephony layer."""
    def synthesise(self, text: str) -> str:
        return text


class MockLLM:
    """Deterministic phrasing: never invents beyond the retrieved answer."""
    def phrase_answer(self, question: str, grounded_answer: str) -> str:
        return grounded_answer


class OpenAILLM:
    """Optional real LLM phrasing, constrained to the retrieved answer."""

    def __init__(self, model: str | None = None):
        self.api_key = os.environ["OPENAI_API_KEY"]
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    def phrase_answer(self, question: str, grounded_answer: str) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content":
                 "Rephrase the answer for a phone call in one or two short "
                 "sentences. Use only facts from the answer. Do not add "
                 "information."},
                {"role": "user", "content":
                 f"Caller asked: {question}\nAnswer: {grounded_answer}"},
            ],
            "temperature": 0,
        }
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read())
        return data["choices"][0]["message"]["content"].strip()


def get_llm() -> LanguageModel:
    if os.getenv("LLM_PROVIDER", "mock").lower() == "openai" \
            and os.getenv("OPENAI_API_KEY"):
        return OpenAILLM()
    return MockLLM()
