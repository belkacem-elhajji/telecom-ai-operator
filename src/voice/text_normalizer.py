"""
src/voice/text_normalizer.py
-----------------------------
Pre-process assistant text before sending it to Piper TTS.

Piper's `fr_FR-siwis-medium` voice has known issues with:
- English loanwords (internet, wifi, roaming, premium...)
- Phone numbers read as one big block
- Acronyms (SIM, PDF, GPS...)
- Emojis, markdown, parentheses, brackets
- Currency symbols, percentages

This module rewrites the text so Piper produces natural-sounding French.
"""
from __future__ import annotations

import re
import unicodedata
from typing import List, Tuple


# =============================================================================
# Phonetic substitutions for English loanwords used in telecom
# =============================================================================
# Mapping: regex pattern (case-insensitive, word-boundary aware) → French phonetic form
PHONETIC_SUBSTITUTIONS: List[Tuple[str, str]] = [
    # Data units glued to numbers (must come BEFORE plain word matches)
    (r"(\d+)\s*Go\b",      r"\1 gigaoctets"),
    (r"(\d+)\s*Mo\b",      r"\1 mégaoctets"),
    (r"(\d+)\s*Ko\b",      r"\1 kilooctets"),
    (r"(\d+)\s*To\b",      r"\1 téraoctets"),

    # Internet / network terms
    (r"\binternet\b",      "internète"),
    (r"\bwi-?fi\b",        "ouifi"),
    (r"\bbluetooth\b",     "bloutousse"),
    (r"\b4g\b",            "quatre G"),
    (r"\b5g\b",            "cinq G"),
    (r"\b3g\b",            "trois G"),
    (r"\bvpn\b",           "V P N"),

    # Telecom products
    (r"\broaming\b",       "rominegue"),
    (r"\bpremium\b",       "prémioume"),
    (r"\bstandard\b",      "stannedare"),
    (r"\bstarter\b",       "starteure"),

    # SIM cards & devices
    (r"\bsim\b",           "S I M"),
    (r"\besim\b",          "e S I M"),
    (r"\bsmartphone\b",    "smartfone"),
    (r"\biphone\b",        "aïfone"),
    (r"\bandroid\b",       "androïde"),

    # Common acronyms
    (r"\bpdf\b",           "P D F"),
    (r"\bgps\b",           "G P S"),
    (r"\bsms\b",           "S M S"),
    (r"\bmms\b",           "M M S"),
    (r"\busb\b",           "U S B"),
    (r"\bapi\b",           "A P I"),
    (r"\bttc\b",           "T T C"),

    # Currencies & units
    (r"\bdh\b",            "dirhams"),
    (r"\bmad\b",           "dirhams"),
    (r"\beur\b",           "euros"),
    (r"€",                 " euros"),
    (r"\$",                " dollars"),
    (r"%",                 " pour cent"),
]


# =============================================================================
# Emoji & symbol stripper
# =============================================================================
# Strip every emoji + most pictographic characters
_EMOJI_RE = re.compile(
    "["
    "\U0001F000-\U0001FFFF"   # emoticons + symbols
    "\U00002600-\U000026FF"   # misc symbols
    "\U00002700-\U000027BF"   # dingbats
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F900-\U0001F9FF"
    "]+",
    flags=re.UNICODE,
)

# Markdown / formatting noise that Piper sometimes vocalises
_MARKDOWN_RE = re.compile(r"[`*_#~\[\]<>{}|]")

# Multiple spaces → single space
_MULTI_SPACE_RE = re.compile(r"\s+")

# Invisible / zero-width / control characters that confuse Piper.
# Includes: ZWSP, ZWNJ, ZWJ, BOM, soft hyphen, directional marks, NBSP variants
_INVISIBLE_CHARS = (
    "\u00a0"   # NBSP — non-breaking space
    "\u00ad"   # SHY — soft hyphen
    "\u200b"   # ZWSP — zero-width space
    "\u200c"   # ZWNJ — zero-width non-joiner
    "\u200d"   # ZWJ — zero-width joiner
    "\u200e"   # LTR mark
    "\u200f"   # RTL mark
    "\u202a"   # LTR embedding
    "\u202b"   # RTL embedding
    "\u202c"   # pop directional formatting
    "\u202d"   # LTR override
    "\u202e"   # RTL override
    "\u2060"   # word joiner
    "\u2061"   # function application
    "\u2062"   # invisible times
    "\u2063"   # invisible separator
    "\u2064"   # invisible plus
    "\ufeff"   # BOM / zero-width no-break space
)
_INVISIBLE_RE = re.compile(f"[{_INVISIBLE_CHARS}]")

# Strip all control characters (categories Cc, Cf) — keeps \n \r \t for now
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


# =============================================================================
# Phone number formatter
# =============================================================================
def _format_phone_number(match: re.Match) -> str:
    """
    Format Moroccan phone numbers for natural French reading.

    "0600000000" → "0 6, 00, 00, 00, 00"
    The comma forces Piper to pause; the leading "0 6" prevents it from
    treating the whole thing as one word.
    """
    digits = re.sub(r"\D", "", match.group(0))
    if len(digits) != 10:
        return match.group(0)
    # Read as: 0 X, XX, XX, XX, XX
    return f"{digits[0]} {digits[1]}, {digits[2:4]}, {digits[4:6]}, {digits[6:8]}, {digits[8:10]}"


_PHONE_RE = re.compile(r"\b0[5-7]\d{8}\b")


# =============================================================================
# Standalone number formatter
# =============================================================================
def _format_long_number(match: re.Match) -> str:
    """
    Insert thin spaces between digit groups for long numbers (>4 digits).
    "300000" → "300 000"
    """
    n = match.group(0)
    if len(n) <= 4:
        return n
    # Group from the right by 3
    rev = n[::-1]
    grouped = " ".join(rev[i:i + 3] for i in range(0, len(rev), 3))
    return grouped[::-1]


_LONG_NUMBER_RE = re.compile(r"\b\d{5,}\b")


# =============================================================================
# Main entry point
# =============================================================================
def normalize_for_tts(text: str) -> str:
    """
    Clean and rewrite text so Piper produces high-quality French speech.

    Pipeline:
      0. Normalize Unicode to NFC (composed accents) and strip invisible chars
      1. Strip emojis
      2. Strip markdown / formatting characters
      3. Apply phonetic substitutions for known problem words
      4. Format phone numbers for natural reading
      5. Format long numbers with thousand-separator spaces
      6. Final whitespace cleanup
    """
    if not text or not text.strip():
        return ""

    out = text

    # 0a. Unicode NFC normalization FIRST — turns "e + ́" into "é" (single codepoint).
    #     This is critical: some LLMs emit decomposed accents that Piper mispronounces.
    out = unicodedata.normalize("NFC", out)

    # 0b. Non-breaking space → regular space (must come BEFORE the kill-all rule)
    out = out.replace("\u00a0", " ").replace("\u202f", " ")  # NBSP + narrow NBSP

    # 0c. Strip all OTHER invisible / zero-width / directional characters
    out = _INVISIBLE_RE.sub("", out)

    # 0d. Strip control characters (except \n \r \t)
    out = _CONTROL_RE.sub("", out)

    # 1. Strip emojis
    out = _EMOJI_RE.sub("", out)

    # 2. Strip markdown / formatting characters
    out = _MARKDOWN_RE.sub("", out)

    # 3. Phonetic substitutions (case-insensitive)
    for pattern, replacement in PHONETIC_SUBSTITUTIONS:
        out = re.sub(pattern, replacement, out, flags=re.IGNORECASE)

    # 4. Phone numbers
    out = _PHONE_RE.sub(_format_phone_number, out)

    # 5. Long numbers
    out = _LONG_NUMBER_RE.sub(_format_long_number, out)

    # 6. Collapse whitespace
    out = _MULTI_SPACE_RE.sub(" ", out).strip()

    return out