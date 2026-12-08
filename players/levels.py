"""XP -> level maths. Pure Python on purpose, so it is trivial to test.

Level L starts at 100 * (L-1)^2 total XP:
  L1: 0   L2: 100   L3: 400   L4: 900   L5: 1600 ...
Early levels come fast, later ones need more effort.
"""
from math import isqrt

XP_PER_STEP = 100


def level_for_xp(xp):
    return isqrt(max(0, xp) // XP_PER_STEP) + 1


def xp_at_level_start(level):
    return XP_PER_STEP * (level - 1) ** 2


def level_progress(xp):
    """Return (level, xp_into_level, xp_needed_for_next, percent)."""
    xp = max(0, xp)
    level = level_for_xp(xp)
    start = xp_at_level_start(level)
    needed = xp_at_level_start(level + 1) - start
    into = xp - start
    return level, into, needed, round(100 * into / needed)
