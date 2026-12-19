from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_voice_webhook_returns_twiml_gather():
    r = client.post("/voice", data={"CallSid": "test-call-1"})
    assert r.status_code == 200
    assert "<Gather" in r.text
    assert "<Say>" in r.text


def test_voice_respond_flow():
    client.post("/voice", data={"CallSid": "test-call-2"})
    r = client.post("/voice/respond", data={
        "CallSid": "test-call-2",
        "SpeechResult": "I was charged twice, I need a refund on my bill",
    })
    assert r.status_code == 200
    assert "refund" in r.text.lower()


def test_simulate_json_endpoint():
    r = client.post("/simulate", json={
        "call_id": "sim-1",
        "utterance": "What is the warranty? Is repair covered?",
    })
    body = r.json()
    assert body["intent"] == "warranty"
    assert body["state"] == "confirming"
    assert body["latency_ms"] >= 0
