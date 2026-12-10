"""Game rules live here (not in views), so every rule is enforced server-side.

The browser only ever sends a *guess*. It never sends a score, XP, or the
correct answer, and the correct answer is not in the page until after answering.
"""
import logging
import random
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F, Sum
from django.utils import timezone

from analyzer.sentiment import analyze_text_full
from players.models import GuestPlayer

from . import achievements, scoring
from .models import Attempt, GameSession, PlayerAchievement, Question, Round, XPTransaction
from .text_rules import InvalidAttempt, clean_attempt  # noqa: F401  (re-exported for views)

logger = logging.getLogger(__name__)

ROUNDS_PER_GAME = 10
STALE_AFTER = timedelta(hours=2)
MIN_SECONDS_BETWEEN_ATTEMPTS = 2  # stops someone hammering the (expensive) model


class GameError(Exception):
    pass


class NoQuestions(GameError):
    pass


class InvalidGuess(GameError):
    pass


class AlreadyAnswered(GameError):
    pass


class SessionClosed(GameError):
    pass


class WrongRound(GameError):
    pass


class ModelUnavailable(GameError):
    pass


class DuplicateAttempt(GameError):
    pass


class TooFast(GameError):
    pass


# ---------------------------------------------------------------- starting
def pick_questions(player, count=ROUNDS_PER_GAME):
    """Random questions, preferring ones this player hasn't seen recently."""
    all_ids = list(Question.objects.filter(is_active=True).values_list("id", flat=True))
    if not all_ids:
        return []
    recent = Round.objects.filter(session__player=player).order_by("-id").values_list("question_id", flat=True)[: count * 2]
    seen = set(recent)
    fresh = [i for i in all_ids if i not in seen]
    pool = fresh if len(fresh) >= count else all_ids
    return random.sample(pool, min(count, len(pool)))


def _abandon_stale(player):
    """Games left untouched for hours are closed (any mode)."""
    GameSession.objects.filter(
        player=player, status=GameSession.Status.ACTIVE, started_at__lt=timezone.now() - STALE_AFTER
    ).update(status=GameSession.Status.ABANDONED)


def get_or_start_vibe_session(player):
    """Resume the player's active game, or start a new one. Returns (session, created)."""
    _abandon_stale(player)

    active = GameSession.objects.filter(
        player=player, mode=GameSession.Mode.VIBE, status=GameSession.Status.ACTIVE
    ).first()
    if active:
        return active, False

    question_ids = pick_questions(player)
    if not question_ids:
        raise NoQuestions()
    with transaction.atomic():
        session = GameSession.objects.create(player=player, mode=GameSession.Mode.VIBE, total_rounds=len(question_ids))
        Round.objects.bulk_create(
            [Round(session=session, question_id=qid, order=i) for i, qid in enumerate(question_ids, start=1)]
        )
    return session, True


# --------------------------------------------------------------- answering
def _check_answerable(rnd, session):
    if session.status != GameSession.Status.ACTIVE:
        raise SessionClosed()
    if rnd.guess is not None:
        raise AlreadyAnswered()
    current = session.rounds.filter(guess__isnull=True).order_by("order").first()
    if current is None or current.order != rnd.order:
        raise WrongRound()


def submit_answer(player, session_id, order, guess):
    """Validate + score one answer. Raises Round.DoesNotExist for someone else's game."""
    if guess not in scoring.LABELS:
        raise InvalidGuess()

    rnd = Round.objects.select_related("question", "session").get(
        session_id=session_id, session__player=player, order=order
    )
    _check_answerable(rnd, rnd.session)

    # Run the REAL model before opening the DB transaction, so we don't hold a
    # database lock while the model is thinking.
    try:
        ai = analyze_text_full(rnd.question.text)
    except Exception as exc:
        logger.exception("Sentiment model failed during a game")
        raise ModelUnavailable() from exc
    ai_label, ai_conf = ai["label"], ai["score"]
    if ai_label not in scoring.LABELS:
        raise ModelUnavailable()

    with transaction.atomic():
        session = GameSession.objects.select_for_update().get(pk=rnd.session_id)
        rnd = Round.objects.select_for_update().select_related("question").get(pk=rnd.pk)
        _check_answerable(rnd, session)  # re-check under lock (blocks double-submits)

        truth = rnd.question.correct_label
        is_correct = guess == truth
        ai_correct = ai_label == truth
        points = scoring.round_points(is_correct, ai_correct)

        rnd.guess = guess
        rnd.is_correct = is_correct
        rnd.ai_label = ai_label
        rnd.ai_confidence = ai_conf
        rnd.ai_probs = ai.get("probs")
        rnd.ai_correct = ai_correct
        rnd.points = points
        rnd.answered_at = timezone.now()
        rnd.save()

        session.score += points
        session.correct_count += int(is_correct)
        session.ai_correct_count += int(ai_correct)

        if session.rounds.filter(guess__isnull=True).exists():
            session.save()
        else:
            _finish(session)
    return rnd, session


def _finish(session):
    """Close the game and award XP exactly once (called inside a transaction,
    and only reachable while status == ACTIVE)."""
    player = GuestPlayer.objects.select_for_update().get(pk=session.player_id)
    xp = scoring.xp_for_session(session.score)
    today = timezone.localdate()

    session.level_before = player.level
    # Unique (session, reason): the database refuses a second award for this game.
    XPTransaction.objects.create(
        player=player, session=session, amount=xp, reason=XPTransaction.Reason.VIBE_SESSION
    )

    player.total_xp += xp
    player.games_played += 1
    player.answers_given += session.total_rounds
    player.correct_answers += session.correct_count
    player.highest_score = max(player.highest_score, session.score)
    player.daily_streak = scoring.next_streak(player.last_played_on, today, player.daily_streak)
    player.last_played_on = today
    player.save(
        update_fields=[
            "total_xp", "games_played", "answers_given", "correct_answers",
            "highest_score", "daily_streak", "last_played_on",
        ]
    )

    session.level_after = player.level
    session.status = GameSession.Status.FINISHED
    session.finished_at = timezone.now()
    session.xp_awarded = xp
    session.save()

    award_achievements(player, session)
    session.level_after = player.level  # achievement XP may have raised it further
    session.save(update_fields=["level_after"])


# ======================================================================
# Beat the AI
# ======================================================================
def get_or_start_beat_session(player):
    """Resume the player's active Beat the AI match, or start one. Returns (session, created)."""
    _abandon_stale(player)
    active = GameSession.objects.filter(
        player=player, mode=GameSession.Mode.BEAT_AI, status=GameSession.Status.ACTIVE
    ).first()
    if active:
        return active, False
    session = GameSession.objects.create(
        player=player, mode=GameSession.Mode.BEAT_AI, total_rounds=scoring.BEAT_ATTEMPTS
    )
    return session, True


def _check_attempt_slot(session, order):
    if session.status != GameSession.Status.ACTIVE:
        raise SessionClosed()
    done = session.attempts.count()
    if order <= done:
        raise AlreadyAnswered()
    if order > done + 1:
        raise WrongRound()


def submit_attempt(player, session_id, order, raw_text, intended):
    """Validate, run the REAL model, score and save one sentence.

    The player only supplies text + the vibe they intended. Outcome, points and XP
    are decided here. Raises GameSession.DoesNotExist for someone else's game.
    """
    session = GameSession.objects.get(pk=session_id, player=player, mode=GameSession.Mode.BEAT_AI)
    _check_attempt_slot(session, order)

    if intended not in scoring.LABELS:
        raise InvalidGuess()
    text, key = clean_attempt(raw_text)  # raises InvalidAttempt with a friendly message

    if Attempt.objects.filter(player=player, text_key=key).exists():
        raise DuplicateAttempt()
    last = Attempt.objects.filter(player=player).order_by("-created_at").values_list("created_at", flat=True).first()
    if last and (timezone.now() - last).total_seconds() < MIN_SECONDS_BETWEEN_ATTEMPTS:
        raise TooFast()

    try:  # real model, outside the DB transaction (don't hold a lock while it thinks)
        ai = analyze_text_full(text)
    except Exception as exc:
        logger.exception("Sentiment model failed during Beat the AI")
        raise ModelUnavailable() from exc
    ai_label, ai_conf = ai["label"], ai["score"]
    if ai_label not in scoring.LABELS:
        raise ModelUnavailable()

    with transaction.atomic():
        session = GameSession.objects.select_for_update().get(pk=session.pk)
        _check_attempt_slot(session, order)  # re-check under lock

        outcome = scoring.beat_outcome(intended, ai_label, ai_conf)
        points = scoring.beat_points(outcome)
        try:
            with transaction.atomic():
                attempt = Attempt.objects.create(
                    session=session, player=player, order=order, text=text, text_key=key,
                    intended_label=intended, ai_label=ai_label, ai_confidence=ai_conf,
                    ai_probs=ai.get("probs"), outcome=outcome, points=points,
                )
        except IntegrityError:  # the database's own duplicate guards fired
            if Attempt.objects.filter(session=session, order=order).exists():
                raise AlreadyAnswered()
            raise DuplicateAttempt()

        session.score += points
        if session.attempts.count() >= session.total_rounds:
            _finish_beat(session)
        else:
            session.save(update_fields=["score"])
    return attempt, session


def _finish_beat(session):
    """Close the match and award XP once, respecting the daily cap
    (called inside a transaction, only while the match is ACTIVE)."""
    player = GuestPlayer.objects.select_for_update().get(pk=session.player_id)
    today = timezone.localdate()

    raw_xp = scoring.beat_raw_xp(session.score)
    earned_today = (
        XPTransaction.objects.filter(
            player=player, reason=XPTransaction.Reason.BEAT_AI_SESSION, created_at__date=today
        ).aggregate(total=Sum("amount"))["total"]
        or 0
    )
    xp = min(raw_xp, max(0, scoring.BEAT_DAILY_XP_CAP - earned_today))

    session.level_before = player.level
    XPTransaction.objects.create(
        player=player, session=session, amount=xp, reason=XPTransaction.Reason.BEAT_AI_SESSION
    )

    # Self-reported results do NOT touch accuracy or highest_score (those stay
    # based on Guess the Vibe's human-labelled questions).
    player.total_xp += xp
    player.games_played += 1
    player.daily_streak = scoring.next_streak(player.last_played_on, today, player.daily_streak)
    player.last_played_on = today
    player.save(update_fields=["total_xp", "games_played", "daily_streak", "last_played_on"])

    session.level_after = player.level
    session.status = GameSession.Status.FINISHED
    session.finished_at = timezone.now()
    session.xp_awarded = xp
    session.save()

    award_achievements(player, session)
    session.level_after = player.level  # achievement XP may have raised it further
    session.save(update_fields=["level_after"])


# ======================================================================
# Achievements
# ======================================================================
def collect_stats(player):
    """Every number an achievement can test, computed from the database."""
    finished_vibe = GameSession.objects.filter(
        player=player, mode=GameSession.Mode.VIBE, status=GameSession.Status.FINISHED
    )
    answered_right = Round.objects.filter(session__player=player, is_correct=True)
    return {
        "games_played": player.games_played,
        "correct_answers": player.correct_answers,
        "daily_streak": player.daily_streak,
        "level": player.level,
        "perfect_reads": finished_vibe.filter(correct_count=F("total_rounds")).count(),
        "ai_beats": finished_vibe.filter(correct_count__gt=F("ai_correct_count")).count(),
        "fooled": Attempt.objects.filter(player=player, outcome=Attempt.Outcome.FOOLED).count(),
        "sarcasm_correct": answered_right.filter(question__category=Question.Category.SARCASM).count(),
        "slang_correct": answered_right.filter(question__category=Question.Category.SLANG).count(),
    }


def award_achievements(player, session):
    """Unlock everything newly earned and pay each reward exactly once.

    Call inside the finishing transaction, with `player` locked and already updated.
    Duplicate claims are impossible: PlayerAchievement has a unique (player, code)
    constraint, and the XP is only paid if that row was really created.
    """
    for _ in range(5):  # XP from one unlock can lift the level and unlock another
        owned = set(PlayerAchievement.objects.filter(player=player).values_list("code", flat=True))
        earned = achievements.newly_earned(collect_stats(player), owned)
        if not earned:
            break
        for a in earned:
            try:
                with transaction.atomic():
                    PlayerAchievement.objects.create(player=player, code=a.code, session=session, xp_awarded=a.xp)
            except IntegrityError:
                continue  # already unlocked (e.g. a racing request): no second reward
            XPTransaction.objects.create(
                player=player, session=None, amount=a.xp, reason=XPTransaction.Reason.ACHIEVEMENT, detail=a.code
            )
            player.total_xp += a.xp
        player.save(update_fields=["total_xp"])


def unlocked_for(session):
    """Achievements unlocked by this game (for the results screens)."""
    items = []
    for pa in session.unlocked.order_by("unlocked_at", "id"):
        definition = achievements.BY_CODE.get(pa.code)
        if definition:
            items.append({"achievement": definition, "xp": pa.xp_awarded})
    return items
