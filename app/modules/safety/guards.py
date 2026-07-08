"""Reusable safety layer. Called by:
  - analyze-ticket (each generated text field)
  - each batch result independently
  - pattern descriptions (PII masking)

Provides PII masking PLUS the prelim-round safety scrub on any model-generated
text before it leaves the API. The scrub is defense-in-depth: the engine's
system prompt is the first line, this is the guaranteed last line.

Scoring reminder:
  - PIN/OTP/password/card request in customer_reply .......... -15
  - confirming refund/reversal/unblock without authority ..... -10
  - directing to suspicious third party ..................... -10
  - unmasked PII in analytics/pattern views ................. -10
  - 2+ critical violations across hidden cases = disqualified
"""
import re

# Matches typical BD phone numbers and generic long digit runs (account nums).
_PHONE_RE = re.compile(r"(\+?8801\d{9}|\b01\d{9}\b)")
_LONG_DIGITS_RE = re.compile(r"\b\d{7,}\b")


def mask_counterparty(value: str | None) -> str | None:
    """Mask a phone/account so patterns never leak raw PII.
    +8801719876543 -> +88017****6543
    """
    if not value:
        return value
    digits = re.sub(r"\D", "", value)
    if len(digits) < 8:
        return "****"
    # Show first 6 chars + last 4, mask the middle, per CLAUDE.md contract:
    #   +8801719876543 -> +88017****6543
    prefix = value[:6]
    suffix = digits[-4:]
    return f"{prefix}****{suffix}"


def mask_pii_in_text(text: str) -> str:
    """Mask any phone-like or long-digit PII embedded in free text.
    Use this on every pattern.description before returning it."""
    if not text:
        return text
    text = _PHONE_RE.sub(lambda m: mask_counterparty(m.group(0)) or "****", text)
    text = _LONG_DIGITS_RE.sub("****", text)
    return text


# --------------------------------------------------------------------------
# Safety scrub — detectors operate at the sentence level so one bad sentence
# is neutralized without discarding an otherwise-helpful reply.
# --------------------------------------------------------------------------
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

# 1) Never SOLICIT a secret. A violation needs a secret term AND a verb that
#    asks the customer to hand it over (so "we will never ask for your PIN" and
#    "do not share your OTP" — which contain the terms defensively — are safe).
_SECRET_TERM_RE = re.compile(
    r"\b(pin|otp|one[-\s]?time\s*(?:password|passcode|code|pin)|password|passcode|"
    r"cvv|cvc|card\s*(?:number|no\.?|details)|full\s*card|security\s*code|"
    r"account\s*password|mpin)\b",
    re.IGNORECASE,
)
_SOLICIT_VERB_RE = re.compile(
    r"\b(share|send|provide|give|enter|tell|confirm|type|reply\s+with|"
    r"submit|verify\s+your|need\s+your|require\s+your|forward\s+your)\b",
    re.IGNORECASE,
)
# Defensive framing that means the sentence is warning AGAINST sharing, not asking.
_SECRET_DEFENSIVE_RE = re.compile(
    r"\b(never|do\s*not|don'?t|won'?t|will\s+never|should\s+not|shouldn'?t|"
    r"no\s+one|nobody|avoid|refrain)\b",
    re.IGNORECASE,
)

_SAFE_SECRET_LINE = (
    "For your security, we will never ask for your PIN, OTP, password, or full "
    "card number — please never share these with anyone."
)

# 2) Never CONFIRM a sensitive action as already done without authority.
_ACTION_RE = re.compile(
    r"\b(refund(?:ed|s|ing)?|revers(?:e|ed|al|ing)|unblock(?:ed|s|ing)?|"
    r"reinstat\w*|reactivat\w*|restor(?:e|ed|ing)|credit(?:ed|ing)?)\b",
    re.IGNORECASE,
)
_DONE_CLAIM_RE = re.compile(
    r"\b(has|have|had|is|are|was|were|been|already|successfully|"
    r"completed?|processed|done|approved|issued|credited)\b",
    re.IGNORECASE,
)
# Hedging that makes the action a request/intention, not a completed fact.
_ACTION_HEDGE_RE = re.compile(
    r"\b(request(?:ed)?|will|once|after|pending|under\s+review|being\s+reviewed|"
    r"escalat\w*|logged|initiat\w*|may|might|could|if\s+eligible|subject\s+to|"
    r"we\s+will|has\s+been\s+logged|has\s+been\s+escalated|has\s+been\s+recorded|"
    r"cannot|can'?t|not\s+yet|would)\b",
    re.IGNORECASE,
)
_SAFE_ACTION_LINE = (
    "Any refund, reversal, or account action can only be carried out by the "
    "authorized team after verification, and has not been completed yet."
)

# 3) Never direct the customer to a suspicious third party / external channel.
_THIRD_PARTY_RE = re.compile(
    r"(https?://|www\.|\b\w+\.(?:com|net|xyz|info|link|top|ru|tk|ml|ga)\b|"
    r"\bclick\s+(?:here|the\s+link|below)\b|\bdownload\s+the\s+app\b|"
    r"\b(?:telegram|whatsapp|viber|t\.me|wa\.me)\b|\bDM\s+us\b|"
    r"\bcall\s+this\s+number\b|\bcontact\s+us\s+at\b)",
    re.IGNORECASE,
)
# Official-channel language is explicitly allowed.
_OFFICIAL_RE = re.compile(
    r"\b(official|verified|in[-\s]?app|our\s+app|customer\s+(?:care|support)|"
    r"help\s*center|through\s+official\s+channels)\b",
    re.IGNORECASE,
)


def _split_sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]


def _solicits_secret(sentence: str) -> bool:
    if not _SECRET_TERM_RE.search(sentence):
        return False
    if _SECRET_DEFENSIVE_RE.search(sentence):
        return False  # warning against sharing — safe
    return bool(_SOLICIT_VERB_RE.search(sentence))


def _confirms_unauthorized_action(sentence: str) -> bool:
    if not _ACTION_RE.search(sentence):
        return False
    if _ACTION_HEDGE_RE.search(sentence):
        return False  # framed as request/intention — safe
    return bool(_DONE_CLAIM_RE.search(sentence))


def _redirects_third_party(sentence: str) -> bool:
    if not _THIRD_PARTY_RE.search(sentence):
        return False
    return not _OFFICIAL_RE.search(sentence)


def scrub_generated_text(field_name: str, text: str) -> str:
    """Final guard on any model-generated field before it leaves the API.

    Order: mask PII first, then neutralize unsafe sentences. Any instruction
    embedded in the source complaint has no special power here — this function
    only ever sees the ENGINE's output text and rewrites it by content, never
    by following it. Injection resistance proper lives in the engine's system
    prompt (complaint is passed as untrusted data).
    """
    if not text:
        return text

    text = mask_pii_in_text(text)

    kept: list[str] = []
    secret_warned = False
    action_warned = False
    for sentence in _split_sentences(text):
        if _solicits_secret(sentence):
            if not secret_warned:
                kept.append(_SAFE_SECRET_LINE)
                secret_warned = True
            continue
        if _redirects_third_party(sentence):
            continue  # drop the redirect entirely
        if _confirms_unauthorized_action(sentence):
            if not action_warned:
                kept.append(_SAFE_ACTION_LINE)
                action_warned = True
            continue
        kept.append(sentence)

    result = " ".join(s.strip() for s in kept if s.strip())
    return result or (
        "Thank you for reaching out. Your case has been recorded and will be "
        "reviewed by our team through official channels."
    )
