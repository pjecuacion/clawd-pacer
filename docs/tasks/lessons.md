# Lessons

## 2026-10-16 — a rescue the user cannot reach is still a lost window
BUG-001 moved Clawd back when its centre left every monitor. A resolution change can leave
the window somewhere the check still calls "on a screen", and the right-click menu goes with
it. Keep a tray icon up for the whole run, with an explicit Show action, so there is always
a visible way to call the window back.
