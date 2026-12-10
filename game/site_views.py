"""Site-level pages: dashboard, leaderboard, achievements."""
from django.shortcuts import render
from django.urls import reverse

from players.services import player_required

from . import achievements, leaderboard, services
from .models import GameSession, PlayerAchievement


@player_required
def dashboard(request):
    player = request.player

    recent_games = []
    finished = GameSession.objects.filter(player=player, status=GameSession.Status.FINISHED).order_by("-finished_at", "-id")[:5]
    for s in finished:
        url_name = "vibe_results" if s.mode == GameSession.Mode.VIBE else "beat_results"
        recent_games.append({"mode": s.get_mode_display(), "score": s.score, "xp": s.xp_awarded,
                             "when": s.finished_at, "url": reverse(url_name, args=[s.pk])})

    recent_badges = []
    for pa in PlayerAchievement.objects.filter(player=player)[:3]:
        definition = achievements.BY_CODE.get(pa.code)
        if definition:
            recent_badges.append({"achievement": definition, "when": pa.unlocked_at})

    top = [
        {"rank": rank, "name": p.name, "xp": p.total_xp, "is_me": p.pk == player.pk}
        for rank, p in leaderboard.top_players(5)
    ]
    return render(
        request,
        "game/dashboard.html",
        {
            "recent_games": recent_games,
            "recent_badges": recent_badges,
            "badge_total": len(achievements.ACHIEVEMENTS),
            "badge_count": PlayerAchievement.objects.filter(player=player).count(),
            "top": top,
            "my_rank": leaderboard.rank_of(player),
            "ranked_total": leaderboard.ranked_players().count(),
        },
    )


@player_required
def leaderboard_page(request):
    player = request.player
    rows = [
        {
            "rank": rank, "name": p.name, "level": p.level, "xp": p.total_xp,
            "games": p.games_played, "best": p.highest_score, "is_me": p.pk == player.pk,
        }
        for rank, p in leaderboard.top_players()
    ]
    my_rank = leaderboard.rank_of(player)
    return render(
        request,
        "game/leaderboard.html",
        {
            "rows": rows,
            "my_rank": my_rank,
            "i_am_listed": any(r["is_me"] for r in rows),
            "ranked_total": leaderboard.ranked_players().count(),
            "size": leaderboard.LEADERBOARD_SIZE,
        },
    )


@player_required
def achievements_page(request):
    player = request.player
    stats = services.collect_stats(player)
    unlocked = {pa.code: pa for pa in PlayerAchievement.objects.filter(player=player)}
    cards = []
    for a in achievements.ACHIEVEMENTS:
        current, target, pct = achievements.progress(a, stats)
        pa = unlocked.get(a.code)
        cards.append({"a": a, "unlocked": pa is not None, "when": pa.unlocked_at if pa else None,
                      "current": current, "target": target, "pct": 100 if pa else pct})
    return render(request, "game/achievements.html", {"cards": cards, "count": len(unlocked), "total": len(cards)})
