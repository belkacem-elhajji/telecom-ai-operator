"""
src/agents/voice_agent.py
--------------------------
Handles speech I/O and produces the spoken reply.
"""
from __future__ import annotations

from src.agents.base import Agent
from src.schemas import CallState, CallStatus
from config import settings
from src.utils import llm, prompts
from src.voice import synthesize, transcribe
from src.language import darija, declines


class VoiceAgent(Agent):
    name = "voice_agent"

    # ------------------------------------------------------------------
    def transcribe(self, state: CallState) -> CallState:
        self._emit(state, "🎙️  Transcribing audio…")
        text = transcribe(state.audio_path) if state.audio_path else state.transcript
        state.transcript = text or state.transcript
        self._emit(state, f"📝 Transcript: {state.transcript!r}")

        # Push transcript event for streaming clients
        from src.orchestration.event_bus import get_current_bus
        bus = get_current_bus()
        if bus is not None and state.transcript:
            bus.emit_transcript(state.transcript)
        return state

    # ------------------------------------------------------------------
    def respond(self, state: CallState) -> CallState:
        """Generate the spoken reply from the current state + tool results."""
        self._emit(state, "💬 Drafting voice response…")
        context = {
            "transcript": state.transcript,
            "intent": state.intent,
            "entities": state.entities,
            "customer": state.customer.model_dump(),
            "tool_results": state.tool_results,
            "escalated": state.escalated,
            "handoff_summary": state.handoff_summary,
        }
        messages = [
            {"role": "system", "content": prompts.VOICE_AGENT_SYSTEM},
            {"role": "user", "content":
                f"Current call state:\n{context}\n\n"
                f"Generate the spoken reply now."},
        ]
        ar = darija(state.transcript)
        # A number alone has no language. Keep the last spoken request's language.
        if state.transcript and not any(c.isalpha() for c in state.transcript):
            last = next((m["content"] for m in reversed(state.conversation_history)
                         if m.get("role") == "user" and any(c.isalpha() for c in m.get("content", ""))), "")
            ar = darija(last)
        result = state.tool_results[-1] if state.tool_results else {}
        data = result.get("output") or {}
        if declines(state.transcript):
            reply = "واخا، ما درت حتى إجراء. شنو نقدر ندير ليك؟" if ar else "Aucune action effectuée. Que souhaitez-vous faire ?"
        elif state.escalated and ar:
            reply = "الطلب ديالك تسجل فطابور الانتظار باش تهضر مع مستشار."
        elif state.escalated:
            reply = ("Démo hors ligne. " if settings.offline_demo else "") + "Demande ajoutée à la file des conseillers."
        elif state.status == CallStatus.FAILED:
            reply = "Impossible de joindre la file des conseillers. Veuillez réessayer."
        elif result.get("success") and result.get("tool_name") == "create_ticket":
            number = data["ticket_id"]
            if ar:
                reply = f"تسجلات الشكاية ديالك تحت رقم {number}."
            else:
                label = "Ticket de démonstration" if settings.fictional_data else "Ticket"
                reply = f"{label} numéro {number} enregistré."
        elif result.get("success") and result.get("tool_name") == "create_appointment":
            from datetime import datetime
            moment = datetime.fromisoformat(data["slot_datetime"])
            if ar:
                reply = moment.strftime("تسجل الموعد ديالك نهار %d/%m/%Y مع %H:%M.")
            else:
                label = "Rendez-vous fictif" if settings.fictional_data else "Rendez-vous"
                reply = label + moment.strftime(" enregistré pour le %d/%m/%Y à %H h %M.")
        elif result and not result.get("success"):
            reply = "ما قدرتش نأكد العملية." if ar else "Impossible de confirmer cette opération."
        elif settings.offline_demo:
            from src.demo import reply as demo_reply
            reply = demo_reply(state)
        elif not state.provider_failed and not state.customer.customer_id and state.intent in {
            "subscription_info", "complaint", "appointment_book", "appointment_check"
        }:
            if settings.fictional_data:
                reply = ("عافاك عطيني رقم الهاتف التجريبي 0600000000." if ar
                         else "Utilisez le numéro fictif 0600000000, s’il vous plaît.")
            else:
                reply = "عافاك عطيني رقم الهاتف ديالك." if ar else "Quel est votre numéro de téléphone ?"
        else:
            if ar:
                messages[0]["content"] += "\nAnswer in concise Moroccan Darija in Arabic script. Keep the actual plan names unchanged."
            try:
                reply = "" if state.provider_failed else llm.chat(messages, temperature=0.4, max_tokens=300)
            except Exception:
                reply = ""
            if not reply or not reply.strip():
                state.provider_failed = True
                state.status = CallStatus.FAILED
                state.outcome = "failed"
                reply = "Service IA indisponible. Vous pouvez demander un conseiller."
                for result in state.tool_results:
                    if result.get("success") and result["tool_name"] in {"create_ticket", "create_appointment"}:
                        reply += " Opération enregistrée, ne la répétez pas."
                        break
        state.response_text = reply.strip()
        self._emit(state, f"🗣️  Reply: {state.response_text!r}")

        # Stream response to clients
        from src.orchestration.event_bus import get_current_bus
        bus = get_current_bus()
        if bus is not None:
            bus.emit_response(state.response_text, final=True)

        # Synthesize speech (silent fallback if Piper is not installed)
        # Do not let a second generative model reinterpret recorded actions.
        state.exact_reply = state.channel == "realtime" and (
            state.escalated or declines(state.transcript)
            or result.get("tool_name") in {"create_ticket", "create_appointment"}
        )
        if settings.live_trial and state.channel == "realtime" and not state.exact_reply:
            return state
        try:
            audio_path = synthesize(
                state.response_text, local_only=state.exact_reply or state.escalated or state.status == CallStatus.FAILED
            )
        except Exception:
            audio_path = None
        if audio_path:
            state.response_audio_path = audio_path
            self._emit(state, "Spoken reply ready")
            if bus is not None:
                bus.emit_audio_ready(audio_path)
        else:
            self._emit(state, "ℹ️  TTS unavailable — text-only reply")
        return state

    # ------------------------------------------------------------------
    def run(self, state: CallState) -> CallState:
        """Convenience: if audio present and no transcript yet, transcribe;
        otherwise produce the response."""
        if state.audio_path and not state.transcript:
            return self.transcribe(state)
        return self.respond(state)
