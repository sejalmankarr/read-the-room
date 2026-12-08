"""Player-name cleaning and validation. Pure Python (no Django imports)."""
import re
import unicodedata

MIN_LEN = 2
MAX_LEN = 20

# letters/digits/underscore (any language), plus space, dot and hyphen
_ALLOWED = re.compile(r"^[\w .\-]+$")

# Very basic moderation: names show on a public leaderboard.
# Extend this list as needed. It is NOT a complete profanity filter.
_BLOCKED = ("fuck", "shit", "bitch", "cunt", "nigger", "nigga", "whore", "slut", "nazi", "rapist")
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t"})


class InvalidName(ValueError):
    """Raised with a user-friendly message."""


def clean_name(raw):
    name = unicodedata.normalize("NFKC", raw or "")
    name = " ".join(name.split())  # trim + collapse any whitespace

    if not (MIN_LEN <= len(name) <= MAX_LEN):
        raise InvalidName(f"Pick a name between {MIN_LEN} and {MAX_LEN} characters.")
    if not _ALLOWED.match(name) or not any(ch.isalnum() for ch in name):
        raise InvalidName("Use letters, numbers, spaces, dots, dashes or underscores only.")

    squashed = re.sub(r"[^a-z]", "", name.lower().translate(_LEET))
    if any(bad in squashed for bad in _BLOCKED):
        raise InvalidName("Please pick a different name.")
    return name
