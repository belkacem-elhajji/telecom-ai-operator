"""Shared guardrails for French, Moroccan Arabic and code-switching."""
import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    # Whisper can join words when it switches alphabets mid-sentence.
    text = re.sub(r"(?<=[\u0621-\u064a])(?=[a-z])|(?<=[a-z])(?=[\u0621-\u064a])", " ", text)
    return " ".join(re.sub(r"[^\w+]", " ", text).split())


def darija(text):
    return bool(re.search(r"[\u0621-\u064a]|\b(?:bghit|baghi|3ndi|mabghitch|chno|wach)\b", text.lower()))


def declines(text):
    """Refusing an action is different from reporting a service that doesn't work."""
    return bool(re.search(
        r"\b(?:pas (?:de |d |un |une )?(?:conseiller|agent|humain|operateur|panne|ticket|plainte|reclamation|rendez vous|transfert)"
        r"|(?:veux|souhaite|desire) (?:pas|plus)|(?:ouvrez|creez|transferez|reservez) pas"
        r"|pas (?:besoin de|envie de)|sans (?:ticket|transfert|conseiller)"
        r"|annuler|annulez|annule|ma ?bghit(?:ch|sh)|ما ?بغيتش|ما ?بغيش|بلا (?:موعد|شكاية|تحويل))\b",
        normalize(text)))


def human_request(text):
    return not declines(text) and bool(re.search(
        r"\b(?:humain|operateur|conseiller|parler a quelqu|(?:parler a|passez moi) (?:un |l )?agent"
        r"|خدمة (?:الزبناء|العملاء)|مستشار|نهضر (?:مع|معا) (?:شي )?(?:واحد|حد)"
        r"|nhd[ae]r m[3a]+a? (?:chi )?(?:wa7ed|wahed|7ed|hed))\b",
        normalize(text)))


def looks_like_outage(text):
    return bool(re.search(
        r"\b(?:j ai un probleme de (?:connexion|reseau)|panne|reclamation|coupure|plainte|شكاية|مشكل|عطل|انقطاع)\b"
        r"|(?:internet|connexion|reseau|wifi|انترنت|النت|الويفي|ويفي|ريزو).{0,32}"
        r"(?:ne (?:marche|fonctionne) (?:pas|plus)|coupe|ما ?(?:كي)?خد[ام]*[مي]*ش|حابس|مقطوع|makaykhdemch)",
        normalize(text)))

