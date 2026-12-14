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
- Result (2026-12-14 11:00 check): still not known whether anything short of
  `claude auth login` works after the refresh key's time. The running Clawd was the OLD version
  (started 21:28 on 12-13, never restarted), so 0.5.0 never met the 05:52 expiry. The renewal at
  about 05:47 was done by the user's own scheduled `claude -p` runs (Claude Code 2.1.341), not
  Clawd: new login key to 13:47:54, refresh key time unchanged (10:31:11). The 10:35 file change
  was only an MCP server's 1-hour login, not the Claude login. At 11:02 the login key still read
  usage fine, but 0.5.0 `--check` said "Login ran out - run `claude auth login`": wrong, it checks
  the refresh key's time before the login key's (BUG-005). Next real test: 13:47 on 2026-12-14.
- Rule: renewing through `claude doctor` is a side effect nobody promises to keep. Clawd must check
  the expiry moved after running it, and say plainly what to do when it did not. No test: process rule.
