"""
Purpose: the tray icon is a way back when Clawd cannot be seen.
Expected: left-click means show, right-click means the menu, "Show Clawd" is the
          first menu item, and a resolution change is reported as "display".
Related: BUG-002 (docs/bugs/BUG-002.md).
Preconditions: the icon add/remove test runs on Windows only and takes the icon
               down again before the test returns.
"""
import sys

import pytest

from clawd_pacer.tray import (ICON_PX, MUTE, QUIT, REFRESH, SHOW, TrayActions,
                              TrayIcon, click_action, icon_rgba, menu_entries,
                              note_from_message, run_command)

win_only = pytest.mark.skipif(not sys.platform.startswith("win"), reason="Windows API")


def test_left_click_shows_and_right_click_opens_menu():
    assert click_action(0x0202) == "show"          # button up
    assert click_action(0x0203) == "show"          # double-click
    assert click_action(0x0205) == "menu"
    assert click_action(0x007B) == "menu"          # context menu
    assert click_action(0x0200) is None            # mouse move is noise


def test_resolution_change_is_a_display_note():
    assert note_from_message(0x007E, 0) == "display"
    assert note_from_message(0x8001, 0x0202) == "show"
    assert note_from_message(0x0001, 0) is None


def test_show_clawd_is_the_first_menu_item():
    labels = [label for _, label, _ in menu_entries(muted=False)]
    assert labels[0] == "Show Clawd"
    assert "Refresh now" in labels and "Mute sounds" in labels and "Quit" in labels
    muted = dict((ident, flags) for ident, _, flags in menu_entries(muted=True))
    plain = dict((ident, flags) for ident, _, flags in menu_entries(muted=False))
    assert muted[MUTE] != plain[MUTE]


def test_menu_commands_call_the_matching_action():
    called = []
    actions = dict(show=lambda: called.append("show"),
                   refresh=lambda: called.append("refresh"),
                   toggle_mute=lambda: called.append("mute"),
                   quit=lambda: called.append("quit"))
    assert run_command(SHOW, **actions) and called == ["show"]
    assert run_command(REFRESH, **actions)
    assert run_command(MUTE, **actions)
    assert run_command(QUIT, **actions)
    assert called == ["show", "refresh", "mute", "quit"]
    assert not run_command(0, **actions)


def test_double_click_shows_once_when_flushed():
    called = []
    tray = TrayIcon(lambda ms, fn: None, TrayActions(
        show=lambda: called.append("show"), refresh=lambda: None,
        toggle_mute=lambda: None, is_muted=lambda: False, quit=lambda: None,
        display_changed=lambda: called.append("display")))
    tray._on_message(0x8001, 0x0202)
    tray._on_message(0x8001, 0x0203)
    tray._on_message(0x007E, 0)
    tray.flush()
    assert called == ["show", "display"]
    tray.flush()
    assert called == ["show", "display"]


def test_icon_is_an_orange_clawd_on_a_dark_tile():
    raw = icon_rgba(ICON_PX)
    assert len(raw) == ICON_PX * ICON_PX * 4

    def pixel(x, y):
        i = (y * ICON_PX + x) * 4
        b, g, r, a = raw[i:i + 4]
        return (r, g, b, a)

    assert pixel(0, 0)[3] == 0
    opaque = {pixel(x, y) for y in range(ICON_PX) for x in range(ICON_PX)
              if pixel(x, y)[3] == 255}
    assert (0xD9, 0x77, 0x57, 255) in opaque
    assert (0x1F, 0x1A, 0x17, 255) in opaque


@win_only
def test_tray_icon_can_be_added_and_removed():
    tray = TrayIcon(lambda ms, fn: None, TrayActions(
        show=lambda: None, refresh=lambda: None, toggle_mute=lambda: None,
        is_muted=lambda: False, quit=lambda: None, display_changed=lambda: None))
    try:
        assert tray.add()
        tray.set_tip("Clawd Pacer — Week 20% · goal 16%")
    finally:
        tray.remove()
