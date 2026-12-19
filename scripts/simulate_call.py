"""Run a scripted call against the state machine -- no server needed.

    python scripts/simulate_call.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.knowledge import KnowledgeBase
from app.state_machine import VoiceAgent

BASE = Path(__file__).resolve().parent.parent
agent = VoiceAgent(KnowledgeBase.from_file(BASE / "data" / "knowledge.json"))

SCRIPT = [
    "Where is my order? When will the delivery arrive?",
    "Yes, thanks",
]
turn = agent.greet("demo-call")
print(f"AGENT [{turn.state.value}]: {turn.reply}")
for line in SCRIPT:
    print(f"CALLER: {line}")
    turn = agent.handle("demo-call", line)
    print(f"AGENT [{turn.state.value}] intent={turn.intent} "
          f"confidence={turn.confidence} latency={turn.latency_ms}ms: "
          f"{turn.reply}")
