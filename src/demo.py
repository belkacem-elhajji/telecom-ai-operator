"""Deterministic examples for French and Darija. No inferred real-world scheduling."""
from datetime import date, datetime, timedelta

from src.schemas.intent import Intent
from src.language import darija, looks_like_outage


def classify(state, text):
    if looks_like_outage(text):
        state.intent = Intent.COMPLAINT.value
        state.entities["complaint_description"] = state.transcript
    elif any(word in text for word in ("abonnement", "forfait", "اشتراك", "الفورفي")):
        state.intent = Intent.SUBSCRIPTION_INFO.value
    elif any(word in text for word in ("موعد", "rendez vous", "rdv")):
        check = any(word in text for word in ("quand", "verifier", "consulter", "voir", "quel", "statut", "فوقاش", "امتى", "وقتاش", "متى"))
        state.intent = (Intent.APPOINTMENT_CHECK if check else Intent.APPOINTMENT_BOOK).value
        if not check and any(d in text for d in ("vendredi", "الجمعة", "جمعه")) and any(
            t in text for t in ("matin", "صباح")
        ):
            today = date.today()
            friday = today + timedelta(days=(4 - today.weekday()) % 7 or 7)
            state.entities.update(appointment_datetime=f"{friday}T09:00:00",
                                  appointment_purpose="Démonstration")
    elif state.intent == Intent.UNKNOWN.value and any(
        word in text for word in ("comment", "wifi", "routeur", "sim")
    ):
        state.intent = Intent.FAQ.value
    if state.intent != Intent.UNKNOWN.value:
        state.intent_confidence = 1.0
    return state


def slot(value):
    return datetime.fromisoformat(value).strftime("%d/%m/%Y à %H h %M")


def reply(state):
    result = state.tool_results[-1] if state.tool_results else {}
    if result and not result.get("success"):
        return "L’opération a échoué. Aucune confirmation disponible."
    tool = result.get("tool_name")
    data = result.get("output") or {}
    if darija(state.transcript):
        if tool == "get_subscription_status":
            return " ".join(
                f"الاشتراك ديالك هو {row['plan_name']} بثمن {row['monthly_price']:g} درهم فالشهر."
                for row in data["subscriptions"]
            ) or "ما لقيت حتى اشتراك."
        if tool == "check_appointment":
            return " ".join(
                datetime.fromisoformat(row["slot_datetime"]).strftime("الموعد ديالك نهار %d/%m/%Y مع %H:%M.")
                for row in data["appointments"]
            ) or "ما لقيت حتى موعد."
        if not tool:
            return ("عافاك عطيني رقم الهاتف التجريبي 0600000000." if not state.customer.customer_id
                    else "عافاك وضح ليا الطلب ديالك.")
    if tool == "lookup_customer":
        return ("Compte fictif identifié. Quelle est votre demande ?" if data.get("found")
                else "Compte introuvable. Utilisez le numéro fictif 0600000000.")
    if tool == "get_subscription_status":
        return " ".join(
            f"{row['plan_name']}, {row['monthly_price']:g} dirhams par mois. Ligne {row['status']}."
            for row in data["subscriptions"]
        ) or "Aucun abonnement trouvé."
    if tool == "create_ticket":
        return f"Ticket de démonstration numéro {data['ticket_id']} enregistré."
    if tool == "create_appointment":
        return f"Rendez-vous fictif enregistré pour le {slot(data['slot_datetime'])}."
    if tool == "check_appointment":
        return " ".join(f"Rendez-vous le {slot(row['slot_datetime'])}." for row in data["appointments"]) or "Aucun rendez-vous."
    if tool == "retrieve_faq":
        return data["hits"][0]["answer"] if data["hits"] else "Aucune réponse dans la FAQ."
    if state.intent == Intent.GOODBYE.value:
        return "Au revoir."
    if not state.customer.customer_id:
        return "Démo hors ligne. Indiquez le numéro fictif 0600000000."
    if state.intent == Intent.APPOINTMENT_BOOK.value:
        return "Pour simuler le créneau du vendredi à 9 heures, dites « rendez-vous vendredi matin »."
    return "Essayez « mon abonnement », « une panne », « rendez-vous vendredi matin » ou « un conseiller »."
