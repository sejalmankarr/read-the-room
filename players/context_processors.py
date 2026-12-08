from .services import get_player


def current_player(request):
    """Makes `player` available in every template (None if not a player yet)."""
    return {"player": get_player(request)}
