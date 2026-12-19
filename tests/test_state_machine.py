from pathlib import Path

from app.knowledge import KnowledgeBase
from app.state_machine import State, VoiceAgent

BASE = Path(__file__).resolve().parent.parent


def make_agent() -> VoiceAgent:
    return VoiceAgent(KnowledgeBase.from_file(BASE / "data" / "knowledge.json"))


def test_greeting_moves_to_awaiting_intent():
    agent = make_agent()
    turn = agent.greet("c1")
    assert turn.state is State.AWAITING_INTENT
    assert "help" in turn.reply.lower()


def test_order_question_resolves_and_confirms():
    agent = make_agent()
    agent.greet("c1")
    turn = agent.handle("c1", "Where is my order? When will delivery arrive?")
    assert turn.intent == "order-status"
    assert turn.state is State.CONFIRMING
    assert turn.confidence >= 0.34
    done = agent.handle("c1", "Yes, thanks")
    assert done.state is State.DONE


def test_human_request_escalates_immediately():
    agent = make_agent()
    agent.greet("c1")
    turn = agent.handle("c1", "I want to talk to a human agent")
    assert turn.escalated is True
    assert turn.state is State.ESCALATED


def test_two_unresolved_turns_escalate():
    agent = make_agent()
    agent.greet("c1")
    first = agent.handle("c1", "zebra quantum banana")
    assert first.intent == "clarify"
    second = agent.handle("c1", "purple elephant spaceship")
    assert second.escalated is True
    assert second.intent == "low_confidence_escalation"


def test_new_question_during_confirmation():
    agent = make_agent()
    agent.greet("c1")
    agent.handle("c1", "How do I return a damaged item for exchange?")
    turn = agent.handle("c1", "What are your support hours, when are you open?")
    assert turn.intent == "hours"
    assert turn.state is State.CONFIRMING


def test_sessions_are_isolated():
    agent = make_agent()
    agent.greet("a")
    agent.greet("b")
    agent.handle("a", "I need a human")
    turn_b = agent.handle("b", "Tell me about the warranty and repair")
    assert turn_b.intent == "warranty"
    assert turn_b.escalated is False
