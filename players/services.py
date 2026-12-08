"""Guest-player session logic.

How it works:
  * On "Start playing" we make a random 256-bit token and keep it in the
    Django session (HttpOnly cookie, so JavaScript can't read it).
  * The database only stores sha256(token). A leaked DB can't be used to
    hijack a player.
  * Leaderboards/URLs use the separate public_id, never the token.
"""
import hashlib
import secrets
from datetime import timedelta
from functools import wraps
from urllib.parse import urlencode

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone

from .models import GuestPlayer

SESSION_KEY = "player_token"
LAST_SEEN_REFRESH = timedelta(minutes=5)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_player(request, name):
    token = secrets.token_urlsafe(32)
    player = GuestPlayer.objects.create(name=name, token_hash=hash_token(token))
    request.session.cycle_key()  # fresh session id for the new player
    request.session[SESSION_KEY] = token
    request._guest_player = player
    return player


def get_player(request):
    """Return this browser's GuestPlayer, or None. Cached per request."""
    if hasattr(request, "_guest_player"):
        return request._guest_player

    player = None
    token = request.session.get(SESSION_KEY)
    if isinstance(token, str) and token:
        player = GuestPlayer.objects.filter(token_hash=hash_token(token)).first()
        if player is None:
            # session says "player" but the record is gone: expired/reset DB
            request.session.pop(SESSION_KEY, None)
            request._stale_player_session = True
        else:
            _touch(request, player)
    request._guest_player = player
    return player


def _touch(request, player):
    """Update last_seen at most every few minutes (cheap), and extend the
    session lifetime so active players don't get logged out."""
    now = timezone.now()
    if now - player.last_seen_at > LAST_SEEN_REFRESH:
        GuestPlayer.objects.filter(pk=player.pk).update(last_seen_at=now)
        player.last_seen_at = now
        request.session.modified = True  # re-saves session => new expiry date


def consume_stale_notice(request):
    if getattr(request, "_stale_player_session", False):
        request._stale_player_session = False
        messages.info(
            request,
            "We couldn't find your saved progress (the session expired or was cleared). "
            "Pick a name to start a fresh profile.",
        )


def player_required(view):
    """Send people without a profile to the welcome screen, then back."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        player = get_player(request)
        if player is None:
            consume_stale_notice(request)
            query = urlencode({"next": request.get_full_path()})
            return redirect(f"{reverse('welcome')}?{query}")
        request.player = player
        return view(request, *args, **kwargs)

    return wrapper
