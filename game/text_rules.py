"""Rules for the sentences players write in Beat the AI. Pure Python (no Django)."""
import re
import unicodedata

MIN_CHARS = 15
MAX_CHARS = 200
MIN_WORDS = 3


class InvalidAttempt(ValueError):
    """Message is safe to show to the player."""


def clean_attempt(raw):
    """Return (clean_text, text_key). text_key ignores case, spaces and punctuation,
    so 'I love it!' and 'i LOVE, it' count as the same sentence."""
    text = " ".join(unicodedata.normalize("NFKC", raw or "").split())

    if len(text) < MIN_CHARS:
        raise InvalidAttempt(f"Write at least {MIN_CHARS} characters so the AI has something to chew on.")
    if len(text) > MAX_CHARS:
        raise InvalidAttempt(f"Keep it under {MAX_CHARS} characters.")
    if len(text.split()) < MIN_WORDS:
        raise InvalidAttempt(f"Use at least {MIN_WORDS} words.")
    if re.search(r"https?://|www\.", text, re.IGNORECASE):
        raise InvalidAttempt("No links, please.")
    if re.search(r"(.)\1{7,}", text):
        raise InvalidAttempt("Too many repeated characters. Write like a human!")

    non_space = len(text.replace(" ", ""))
    letters = sum(ch.isalpha() for ch in text)
    if non_space == 0 or letters / non_space < 0.5:
        raise InvalidAttempt("Use real words, not just symbols or numbers.")

    key = "".join(ch for ch in text.casefold() if ch.isalnum())[:MAX_CHARS]
    return text, key
