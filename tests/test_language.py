"""Cross-language behavior. These tests use no provider credentials."""
from unittest.mock import Mock

import pytest

from config import settings
from src.agents.intent_agent import IntentAgent
from src.agents.escalation_agent import EscalationAgent
from src.agents.tool_agent import ToolAgent
from src.agents.voice_agent import VoiceAgent
from src.language import normalize
from src.schemas import CallState, CustomerProfile
from src.utils import llm


@pytest.mark.parametrize('text', [
    "Pas d'agent, merci", "Je ne souhaite pas ouvrir un ticket",
    "ما بغيتش نفتح شكاية", "ma bghitch un conseiller", "Annulez le rendez-vous",
])
@pytest.mark.parametrize('demo', [True, False])
def test_refusal_precedes_provider_and_actions(text, demo, monkeypatch):
    monkeypatch.setattr(settings, 'offline_demo', demo)
    model = Mock(side_effect=AssertionError)
    monkeypatch.setattr(llm, 'chat_structured', model)
    state = IntentAgent().run(CallState(transcript=text, pending_intent="complaint"))
    assert not state.pending_intent
    assert not EscalationAgent().should_escalate(state)[0]
    assert ToolAgent()._policy_choice(state).tool_name == 'none'
    model.assert_not_called()


@pytest.mark.parametrize('text', [
    'Mon réseau ne fonctionne plus', 'الانترنت ما كيخدمش', 'La connexion ما خداماش',
])
def test_negated_service_is_an_outage(text):
    s = CallState(transcript=text, customer=CustomerProfile(customer_id=1))
    assert ToolAgent()._policy_choice(IntentAgent().run(s)).tool_name == 'create_ticket'


def test_preserve_arabic_and_separate_scripts():
    assert normalize('الرَّقْمduTéléphone') == 'الرقم dutelephone'


def test_unclear_spoken_request_is_not_consent_to_transfer():
    state = CallState(channel='realtime', intent='unknown', transcript='ceci est un message trop confus pour comprendre')
    assert not EscalationAgent().should_escalate(state)[0]


def test_factual_realtime_reply_uses_saved_id(monkeypatch):
    monkeypatch.setattr(settings, 'offline_demo', False)
    monkeypatch.setattr(settings, 'live_trial', True)
    audio = Mock(return_value='confirmed.wav')
    monkeypatch.setattr('src.agents.voice_agent.synthesize', audio)
    state = CallState(channel='realtime', transcript='عندي مشكل', tool_results=[
        dict(tool_name='create_ticket', success=True, output={'ticket_id': 87})])
    VoiceAgent().respond(state)
    assert state.exact_reply and '87' in state.response_text
    audio.assert_called_once_with(state.response_text, local_only=True)


def test_missing_customer_cannot_trigger_generated_tool(monkeypatch):
    model = Mock(side_effect=AssertionError)
    monkeypatch.setattr(settings, 'offline_demo', False)
    monkeypatch.setattr(llm, 'chat_structured', model)
    state = CallState(intent='complaint', transcript='Panne de fibre')
    assert not ToolAgent().run(state).tool_calls
    model.assert_not_called()

