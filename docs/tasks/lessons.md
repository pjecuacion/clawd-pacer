# Lessons

## 2026-10-16 — a rescue the user cannot reach is still a lost window
BUG-001 moved Clawd back when its centre left every monitor. A resolution change can leave
the window somewhere the check still calls "on a screen", and the right-click menu goes with
it. Keep a tray icon up for the whole run, with an explicit Show action, so there is always
a visible way to call the window back.

## 2026-12-13 — step 0 for BUG-003: which `claude` command renews the login file?
- Guess: a no-chat command makes Claude Code renew the expired key in `~/.claude/.credentials.json`.
- Experiment (real login, key expired at 19:58 local; CLAUDE*/ANTHROPIC* env vars removed so it
  behaves like Clawd's own process; only expiry times and short hashes were looked at, never keys):
  - `claude auth status`: exit 0, file unchanged. It only reads. Its `loginExpiresAt` is the
    REFRESH key's expiry (`refreshTokenExpiresAt`), not the login key's.
  - `claude doctor < /dev/null`: exit 0 in about 20 s, no keypress needed. File rewritten: new login key
    (8 h, to 05:52), NEW refresh key (it rotates on every renewal), `mcpOAuth` kept. After it,
    `python -m clawd_pacer --check` read usage fine.
  - `refreshTokenExpiresAt` did NOT move (still 2026-12-13 23:31 UTC = 2026-12-14 10:31 local).
- Result: approach A works with `claude doctor` (Claude Code version 2.1.341). Rotation is real, so
  Clawd writing the file itself (approach B) really could log out the terminal Claude Code.
- Open: after the refresh key runs out (10:31 on 2026-12-14), does anything short of
  `claude auth login` bring it back? Check then.
- Rule: renewing through `claude doctor` is a side effect nobody promises to keep. Clawd must check
  the expiry moved after running it, and say plainly what to do when it did not. No test: process rule.
