"""
Purpose: Clawd must never stay lost off screen, and a second launch must call it back.
Expected: a window whose middle is on no screen is "lost"; the corner spot sits inside
          the work area; firing the summon signal is seen once by the running Clawd.
Related: BUG-001 (docs/bugs/BUG-001.md).
Preconditions: real-Windows tests run on Windows only (unique event name, no UI).
"""
import sys

import pytest

from clawd_pacer.screen import corner_spot, is_lost, should_rescue

win_only = pytest.mark.skipif(not sys.platform.startswith("win"), reason="Windows API")


def only_box(left, top, right, bottom):
    """Fake 'monitor lookup': a single screen covering this box."""
    return lambda x, y: left <= x < right and top <= y < bottom


def test_window_left_behind_after_resolution_shrinks_is_lost():
    # Was at x=3500 on a 3840-wide screen; screen is now 1920 wide.
    assert is_lost(3500, 1900, 170, 250, on_monitor=only_box(0, 0, 1920, 1080))


def test_window_on_screen_is_not_lost():
    assert not is_lost(1700, 800, 170, 250, on_monitor=only_box(0, 0, 1920, 1080))


def test_window_half_past_the_edge_is_not_lost():
    assert not is_lost(1800, 800, 170, 250, on_monitor=only_box(0, 0, 1920, 1080))


def test_window_on_second_monitor_is_not_lost():
    two = lambda x, y: only_box(0, 0, 1920, 1080)(x, y) or only_box(1920, 0, 3840, 1080)(x, y)
    assert not is_lost(3000, 500, 170, 250, on_monitor=two)


def test_corner_spot_is_inside_work_area():
    assert corner_spot((0, 0, 1920, 1040), 170, 250) == (1920 - 170 - 24, 1040 - 250 - 24)


def test_corner_spot_never_goes_past_top_left():
    assert corner_spot((0, 0, 100, 100), 170, 250) == (0, 0)


def test_hidden_or_tiny_window_needs_rescue():
    on = only_box(0, 0, 1920, 1080)
    assert should_rescue(False, 100, 100, 170, 250, on)
    assert should_rescue(True, 100, 100, 8, 8, on)
    assert should_rescue(True, 3500, 1900, 170, 250, on)
    assert not should_rescue(True, 1700, 800, 170, 250, on)


@win_only
def test_real_screen_check():
    from clawd_pacer.screen import point_on_a_monitor, work_area
    left, top, right, bottom = work_area()
    assert right > left and bottom > top
    assert point_on_a_monitor(left + 1, top + 1)
    assert not point_on_a_monitor(-1_000_000, -1_000_000)


@win_only
def test_second_launch_summons_running_clawd_once():
    from clawd_pacer.summon import SummonSignal
    name = "Local\ClawdPacerTest-BUG-001-summon"
    running, second_launch = SummonSignal(name), SummonSignal(name)
    try:
        assert not running.was_fired()
        second_launch.fire()
        assert running.was_fired()
        assert not running.was_fired()     # seen once, then reset
    finally:
        second_launch.release()
        running.release()
