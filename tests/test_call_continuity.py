from unittest.mock import Mock
import pytest
from config import settings
from src.agents.intent_agent import IntentAgent
from src.agents.voice_agent import VoiceAgent
from src.schemas import CallState
from src.utils import llm
from api.services.openai_realtime_service import build_realtime_session_config


@pytest.mark.parametrize('msg', ['Comment ?', 'Tu peux répéter ?', 'عاود عافاك', '3awed'])
def test_repeat_keeps_unidentified_request(msg, monkeypatch):
    monkeypatch.setattr(settings, 'offline_demo', False)
    monkeypatch.setattr(settings, 'live_trial', True)
    provider = Mock(side_effect=AssertionError)
    monkeypatch.setattr(llm, 'chat_structured', provider)
    state = CallState(channel='realtime', transcript=msg, pending_intent='complaint',
                      pending_entities={'complaint_description':'fibre'})
    IntentAgent().run(state)
    assert state.intent == 'complaint' and state.entities == state.pending_entities
    VoiceAgent().respond(state)
    assert '0600000000' in state.response_text and not state.tool_calls
    provider.assert_not_called()


def test_repeat_after_resolution_cannot_reopen_ticket(monkeypatch):
    monkeypatch.setattr(settings, 'offline_demo', True)
    state = IntentAgent().run(CallState(transcript='Comment ?'))
    assert state.intent != 'complaint' and not state.pending_intent


def test_trial_number_avoids_provider_roundtrip(monkeypatch):
    monkeypatch.setattr(settings,'offline_demo',False)
    monkeypatch.setattr(settings,'live_trial',True)
    provider = Mock(side_effect=AssertionError)
    monkeypatch.setattr(llm,'chat_structured',provider)
    state = IntentAgent().run(CallState(transcript='06 00 00 00 00.',pending_intent='complaint'))
    assert state.intent == 'customer_lookup' and state.entities == {'phone_number':'0600000000'}
    provider.assert_not_called()


def test_no_seed_text_in_auto_transcription(monkeypatch):
    monkeypatch.setattr(settings,'openai_realtime_language','auto')
    cfg = build_realtime_session_config()['audio']['input']['transcription']
    assert 'prompt' not in cfg and 'language' not in cfg


@pytest.mark.parametrize('msg,expected', [
    ("J'ai un problème de connexion.", True),
    ("Je n'ai pas de problème de connexion.", False),
    ("Comment éviter un problème de connexion ?", False),
])
def test_connection_issue(msg,expected):
    from src.language import looks_like_outage
    assert looks_like_outage(msg) is expected
