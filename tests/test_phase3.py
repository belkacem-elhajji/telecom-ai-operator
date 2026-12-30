"""Provider boundaries and regression checks. Never contact an external service."""
import wave
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.services.orchestration_service import get_orchestrator
from config import settings
from src.agents import voice_agent
from src.db.bootstrap import bootstrap
from src.db.engine import session_scope
from src.db.models import Customer, Subscription
from src.schemas import CallState, CallStatus
from src.schemas.intent import IntentResult
from src.schemas.tools import ToolResult
from src.tools import handoff_tools
from src.utils import llm


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "artifacts_dir", str(tmp_path))
    monkeypatch.setattr(handoff_tools, "_HANDOFF_QUEUE", [])
    monkeypatch.setattr(voice_agent, "synthesize", lambda *a, **kw: None)
    with TestClient(app) as c:
        yield c


def test_demo_seed_and_routes(client, monkeypatch):
    bootstrap()
    with session_scope() as db:
        assert db.query(Customer).count() == db.query(Subscription).count() == 1
    monkeypatch.setattr(llm, "chat", Mock(side_effect=AssertionError))
    monkeypatch.setattr(llm, "chat_structured", Mock(side_effect=AssertionError))
    health = client.get("/api/health").json()
    assert health["offline_demo"] and not health["mysql"] and not health["groq"]
    assert client.post("/api/realtime/webrtc/offer", json={"sdp": "test"}).status_code == 409
    first = client.post("/api/chat", json={"message": "Mon abonnement ?"}).json()
    assert "0600000000" in first["response"]
    reply = client.post("/api/chat", json={"message": "0600000000", "session_id": first["session_id"]})
    assert "Fibre Démo" in reply.json()["response"]
    llm.chat.assert_not_called()
    llm.chat_structured.assert_not_called()


def bridge(client, message, sid=None):
    return client.post("/api/realtime/tool", json={
        "name": "process_customer_turn",
        "arguments": {"message": message, "session_id": sid, "language": "fr"},
    }).json()["output"]


def test_outage_and_real_handoff(client, monkeypatch):
    # Engine was created against disposable SQLite. Only change provider routing.
    monkeypatch.setattr(settings, "offline_demo", False)
    outage = Mock(side_effect=RuntimeError("private diagnostic"))
    monkeypatch.setattr(llm, "chat_structured", outage)
    monkeypatch.setattr(llm, "chat", outage)
    monkeypatch.setattr(voice_agent, "transcribe", lambda _: "Mon abonnement")
    for result in (
        client.post("/api/chat", json={"message": "Mon abonnement"}),
        client.post("/api/audio", files={"audio_file": ("example.wav", b"fixture")}),
    ):
        assert result.status_code == 503
        assert "indisponible" in result.text and "private diagnostic" not in result.text
    failed = bridge(client, "Mon abonnement")
    assert not failed["success"] and failed["status"] == "failed"
    outage.reset_mock()
    h = bridge(client, "Je veux parler à un conseiller humain", failed["session_id"])
    assert h["success"] and h["escalated"] and h["handoff_summary"]
    bridge(client, "Un conseiller", h["session_id"])
    assert client.get("/api/handoffs").json()["total"] == 1
    outage.assert_not_called()


def test_refused_handoff(client, monkeypatch):
    monkeypatch.setattr(get_orchestrator().escalation.mcp, "call", lambda *a: ToolResult(
        tool_name="handoff_to_human", success=True, output={"queued": False}
    ))
    result = bridge(client, "Un conseiller humain")
    assert not result["success"] and not result["escalated"]
    assert client.get("/api/handoffs").json()["total"] == 0


def test_no_second_model_choice_after_lookup(client, monkeypatch):
    monkeypatch.setattr(settings, "offline_demo", False)
    nlu = Mock(return_value=IntentResult(intent="customer_lookup", confidence=1,
                                        entities={"phone_number": "0600000000"}))
    monkeypatch.setattr(llm, "chat_structured", nlu)
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: "Compte identifié")
    assert client.post("/api/chat", json={"message": "0600000000"}).status_code == 200
    assert nlu.call_count == 1


def test_blank_provider_reply(client, monkeypatch):
    monkeypatch.setattr(settings, "offline_demo", False)
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: "  ")
    state = get_orchestrator().voice.respond(CallState(transcript="bonjour"))
    assert state.status == CallStatus.FAILED and "indisponible" in state.response_text


def test_faster_whisper_decoder(tmp_path):
    from faster_whisper.audio import decode_audio
    sample = tmp_path / "short.wav"
    with wave.open(str(sample), "wb") as file:
        file.setparams((1, 2, 16000, 0, "NONE", ""))
        file.writeframes(bytes(32000))
    assert len(decode_audio(str(sample))) == 16000
