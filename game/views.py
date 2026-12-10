from collections import Counter

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from players.services import player_required

from . import scoring, services, text_rules
from .models import GameSession, Round


def _get_session(request, session_id):
    """Only the owner can see a game. Anyone else gets a 404."""
    return get_object_or_404(GameSession, pk=session_id, player=request.player, mode=GameSession.Mode.VIBE)


@player_required
def hub(request):
    def active_game(mode):
        return GameSession.objects.filter(
            player=request.player, mode=mode, status=GameSession.Status.ACTIVE
        ).first()

    vibe = active_game(GameSession.Mode.VIBE)
    beat = active_game(GameSession.Mode.BEAT_AI)
    return render(
        request,
        "game/hub.html",
        {
            "active": vibe,
            "answered": vibe.rounds.filter(guess__isnull=False).count() if vibe else 0,
            "beat_active": beat,
            "beat_done": beat.attempts.count() if beat else 0,
            "beat_cap": scoring.BEAT_DAILY_XP_CAP,
            "beat_attempts": scoring.BEAT_ATTEMPTS,
        },
    )


@require_POST
@player_required
def vibe_start(request):
    try:
        session, _created = services.get_or_start_vibe_session(request.player)
    except services.NoQuestions:
        messages.error(request, "No questions found. Run: python manage.py seed_questions")
        return redirect("play_hub")
    return redirect("vibe_session", session_id=session.pk)


@player_required
def vibe_session(request, session_id):
    session = _get_session(request, session_id)
    if session.status == GameSession.Status.FINISHED:
        return redirect("vibe_results", session_id=session.pk)
    if session.status == GameSession.Status.ABANDONED:
        messages.info(request, "That game timed out. Start a new one!")
        return redirect("play_hub")
    current = session.rounds.filter(guess__isnull=True).order_by("order").first()
    return redirect("vibe_round", session_id=session.pk, order=current.order)


@player_required
def vibe_round(request, session_id, order):
    session = _get_session(request, session_id)
    if session.status == GameSession.Status.ABANDONED:
        messages.info(request, "That game timed out. Start a new one!")
        return redirect("play_hub")

    rounds = list(session.rounds.select_related("question"))
    rnd = next((r for r in rounds if r.order == order), None)
    if rnd is None:
        raise Http404
    current = next((r for r in rounds if not r.answered), None)
    if not rnd.answered and current is not None and rnd.order != current.order:
        return redirect("vibe_round", session_id=session.pk, order=current.order)  # no skipping ahead

    answered_count = sum(1 for r in rounds if r.answered)
    context = {
        "session": session,
        "rnd": rnd,
        "progress_pct": round(100 * answered_count / session.total_rounds),
        "choices": [scoring.meta(label) for label in scoring.LABELS],
    }
    if rnd.answered:  # the correct answer is only put in the page AFTER answering
        probs = rnd.ai_probs or {}
        context.update(
            you=scoring.meta(rnd.guess),
            truth=scoring.meta(rnd.question.correct_label),
            ai=scoring.meta(rnd.ai_label),
            explanation=scoring.explain(rnd.question.correct_label, rnd.guess, rnd.ai_label, rnd.ai_confidence or 0),
            distribution=[
                {**scoring.meta(label), "pct": probs.get(label, 0), "is_pred": label == rnd.ai_label}
                for label in scoring.LABELS
            ],
            is_last=rnd.order == session.total_rounds,
            next_order=rnd.order + 1,
        )
    return render(request, "game/round.html", context)


@require_POST
@player_required
def vibe_answer(request, session_id, order):
    session = _get_session(request, session_id)  # 404 if it isn't yours
    try:
        services.submit_answer(request.player, session.pk, order, request.POST.get("guess", ""))
    except Round.DoesNotExist:
        raise Http404
    except services.InvalidGuess:
        messages.error(request, "Pick one of the three vibes.")
    except services.ModelUnavailable:
        messages.error(
            request,
            "The AI model couldn't run right now, so that answer wasn't counted. "
            "Check your internet (the first run downloads the model) and try again.",
        )
    except services.AlreadyAnswered:
        pass  # double-click or refresh: just show the result that already exists
    except (services.SessionClosed, services.WrongRound):
        return redirect("vibe_session", session_id=session.pk)
    return redirect("vibe_round", session_id=session.pk, order=order)


@player_required
def vibe_results(request, session_id):
    session = _get_session(request, session_id)
    if session.status != GameSession.Status.FINISHED:
        return redirect("vibe_session", session_id=session.pk)

    review = [
        {
            "order": r.order,
            "text": r.question.text,
            "you": scoring.meta(r.guess),
            "truth": scoring.meta(r.question.correct_label),
            "ai": scoring.meta(r.ai_label),
            "you_ok": r.is_correct,
            "ai_ok": r.ai_correct,
            "points": r.points,
        }
        for r in session.rounds.select_related("question")
    ]
    return render(
        request,
        "game/results.html",
        {
            "session": session,
            "review": review,
            "beat_ai": session.correct_count > session.ai_correct_count,
            "tied_ai": session.correct_count == session.ai_correct_count,
            "unlocked": services.unlocked_for(session),
        },
    )


# ======================================================================
# Beat the AI
# ======================================================================
def _get_beat_session(request, session_id):
    return get_object_or_404(GameSession, pk=session_id, player=request.player, mode=GameSession.Mode.BEAT_AI)


def _form_context(session, done, text="", intended="", error=""):
    return {
        "session": session,
        "order": done + 1,
        "attempt": None,
        "progress_pct": round(100 * done / session.total_rounds),
        "choices": [scoring.meta(label) for label in scoring.LABELS],
        "max_chars": text_rules.MAX_CHARS,
        "text": text,
        "intended": intended,
        "error": error,
    }


@require_POST
@player_required
def beat_start(request):
    session, _created = services.get_or_start_beat_session(request.player)
    return redirect("beat_session", session_id=session.pk)


@player_required
def beat_session(request, session_id):
    session = _get_beat_session(request, session_id)
    if session.status == GameSession.Status.FINISHED:
        return redirect("beat_results", session_id=session.pk)
    if session.status == GameSession.Status.ABANDONED:
        messages.info(request, "That match timed out. Start a new one!")
        return redirect("play_hub")
    return redirect("beat_attempt", session_id=session.pk, order=session.attempts.count() + 1)


@player_required
def beat_attempt(request, session_id, order):
    session = _get_beat_session(request, session_id)
    if session.status == GameSession.Status.ABANDONED:
        messages.info(request, "That match timed out. Start a new one!")
        return redirect("play_hub")

    attempts = list(session.attempts.all())
    done = len(attempts)
    if order < 1:
        raise Http404

    if order <= done:  # reveal an attempt that was already submitted
        attempt = attempts[order - 1]
        probs = attempt.ai_probs or {}
        return render(
            request,
            "game/attempt.html",
            {
                "session": session,
                "order": order,
                "attempt": attempt,
                "progress_pct": round(100 * done / session.total_rounds),
                "you": scoring.meta(attempt.intended_label),
                "ai": scoring.meta(attempt.ai_label),
                "explanation": scoring.beat_explain(
                    attempt.intended_label, attempt.ai_label, attempt.ai_confidence, attempt.outcome
                ),
                "distribution": [
                    {**scoring.meta(label), "pct": probs.get(label, 0), "is_pred": label == attempt.ai_label}
                    for label in scoring.LABELS
                ],
                "fool_confidence": int(scoring.FOOL_CONFIDENCE),
                "is_last": order == session.total_rounds,
                "next_order": order + 1,
            },
        )

    if session.status != GameSession.Status.ACTIVE:
        return redirect("beat_results", session_id=session.pk)
    if order != done + 1:
        return redirect("beat_attempt", session_id=session.pk, order=done + 1)
    return render(request, "game/attempt.html", _form_context(session, done))


@require_POST
@player_required
def beat_submit(request, session_id, order):
    session = _get_beat_session(request, session_id)  # 404 if it isn't yours
    raw_text = request.POST.get("text", "")
    intended = request.POST.get("intended", "")
    error = ""
    try:
        services.submit_attempt(request.player, session.pk, order, raw_text, intended)
    except GameSession.DoesNotExist:
        raise Http404
    except services.InvalidAttempt as exc:
        error = str(exc)
    except services.InvalidGuess:
        error = "Pick the vibe you intended: positive, neutral or negative."
    except services.DuplicateAttempt:
        error = "You've already tried that sentence. Write a new one!"
    except services.TooFast:
        error = "Slow down a little and try again in a couple of seconds."
    except services.ModelUnavailable:
        error = (
            "The AI model couldn't run right now, so that attempt wasn't counted. "
            "Check your internet (the first run downloads the model) and try again."
        )
    except services.AlreadyAnswered:
        pass  # double-click/refresh: show the result that already exists
    except (services.SessionClosed, services.WrongRound):
        return redirect("beat_session", session_id=session.pk)

    if error:  # re-show the form with what they typed, so nothing is lost
        done = session.attempts.count()
        if order != done + 1:
            return redirect("beat_session", session_id=session.pk)
        return render(request, "game/attempt.html", _form_context(session, done, raw_text, intended, error))
    return redirect("beat_attempt", session_id=session.pk, order=order)


@player_required
def beat_results(request, session_id):
    session = _get_beat_session(request, session_id)
    if session.status != GameSession.Status.FINISHED:
        return redirect("beat_session", session_id=session.pk)

    attempts = list(session.attempts.all())
    counts = Counter(a.outcome for a in attempts)
    raw_xp = scoring.beat_raw_xp(session.score)
    return render(
        request,
        "game/beat_results.html",
        {
            "session": session,
            "review": [
                {"order": a.order, "text": a.text, "you": scoring.meta(a.intended_label),
                 "ai": scoring.meta(a.ai_label), "conf": a.ai_confidence, "outcome": a.outcome, "points": a.points}
                for a in attempts
            ],
            "fooled": counts["fooled"],
            "confused": counts["confused"],
            "agreed": counts["agreed"],
            "raw_xp": raw_xp,
            "capped": session.xp_awarded < raw_xp,
            "daily_cap": scoring.BEAT_DAILY_XP_CAP,
            "unlocked": services.unlocked_for(session),
        },
    )
