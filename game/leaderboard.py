"""Global leaderboard. Only players who finished at least one game are ranked.

Order: most XP, then best score, then who joined first (so ranks are never ambiguous).
Only the display name and public stats leave the server, never IDs or sessions.
"""
from django.db.models import Q

from players.models import GuestPlayer

LEADERBOARD_SIZE = 50
ORDER = ("-total_xp", "-highest_score", "created_at", "id")


def ranked_players():
    return GuestPlayer.objects.filter(games_played__gte=1)


def top_players(limit=LEADERBOARD_SIZE):
    """List of (rank, player) for the top `limit` players."""
    return list(enumerate(ranked_players().order_by(*ORDER)[:limit], start=1))


def rank_of(player):
    """1-based rank, or None if the player hasn't finished a game yet."""
    if player.games_played < 1:
        return None
    same_xp = Q(total_xp=player.total_xp)
    same_score = same_xp & Q(highest_score=player.highest_score)
    same_joined = same_score & Q(created_at=player.created_at)
    ahead = ranked_players().filter(
        Q(total_xp__gt=player.total_xp)
        | (same_xp & Q(highest_score__gt=player.highest_score))
        | (same_score & Q(created_at__lt=player.created_at))
        | (same_joined & Q(id__lt=player.id))
    )
    return ahead.count() + 1
