"""
Purpose: a sleeping Clawd must not say awake lines when clicked.
Expected: while the status is sleepy (or not known yet), every poke line comes from the
          sleepy list, so no "Still here, still counting." or "0% this week";
          an awake Clawd still uses the normal poke lines.
Related: BUG-004 (docs/bugs/BUG-004.md).
Preconditions: none. Seeded random.Random, no window, no sound device.
"""
import random

from clawd_pacer.personality import Personality
from clawd_pacer.quips import QUIPS
from clawd_pacer.status import Status, error_status


def pokes(p, n=20):
    return [p.poke().text for _ in range(n)]


def test_sleepy_poke_uses_sleepy_lines():
    p = Personality(random.Random(7))
    p.status = error_status("Login expired - open Claude Code to wake me")
    assert set(pokes(p)) <= set(QUIPS["sleepy"])


def test_poke_before_first_status_is_sleepy():
    p = Personality(random.Random(7))
    assert set(pokes(p)) <= set(QUIPS["sleepy"])


def test_awake_poke_still_boops_with_poke_lines():
    p = Personality(random.Random(7))
    p.status = Status("ok", "l1", "l2", 20.0, 16.0, 5.0, 2)
    awake = {line.format(used=20) for line in QUIPS["poke"]}
    assert set(pokes(p)) <= awake
    assert p.poke().sound == "boop" and p.poke().pose == "hop"
