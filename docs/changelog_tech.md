# Changelog (technical)

## [0.5.0] - 2026-12-13
- Files added: clawd_pacer/renew.py (Renewer, clean_env, find_claude, run_quietly),
  tests/bugs/BUG-003-stale-login.test.py, tests/unit/login-renew.test.py.
- Files changed: credentials.py (LoginExpired subclass; load_token(path, now_ms) checks
  refreshTokenExpiresAt first -> FULL_LOGIN_HINT), app.py (get_status(renewer); App owns one Renewer),
  __main__.py (--check builds a Renewer), usage_client.py (401/403 hint), quips.py (sleepy line).
- Renewal: expired accessToken -> run `<claude> doctor` (stdin/out/err DEVNULL, 60 s timeout,
  CREATE_NO_WINDOW, CLAUDE*/ANTHROPIC*/USE_*_OAUTH env vars removed) -> re-read the file.
  If still expired, remember the file's mtime and do not run it again until the mtime changes.
  A lock serialises the poll thread and a right-click Refresh.
- API change: app.get_status() now needs a Renewer argument.
- Migration: none. Quit and restart Clawd to pick it up.

## [0.4.1] - 2026-12-13
- Files changed: clawd_pacer/personality.py (poke() picks the "sleepy" quip category when the
  status is sleepy or None; sound "boop" and pose "hop" unchanged).
- Files added: tests/bugs/BUG-004-sleepy-poke.test.py, docs/bugs/BUG-003.md, docs/bugs/BUG-004.md.
- Migration: none. Quit and restart Clawd to pick it up.

## [0.4.0] - 2026-10-16
- Files added: clawd_pacer/tray.py (TrayIcon via Shell_NotifyIconW, no extra packages),
  tests/unit/tray-menu.test.py, docs/bugs/BUG-002.md
- Files changed: app.py (tray for the whole run; _bring_back shared by the tray and the summon event;
  tip follows status line 1), window.py (come_back toggles topmost and calls place_topmost so a stale
  Tk position cannot leave the HWND behind; rescue uses GetWindowRect), screen.py (window_box,
  should_rescue, place_topmost).
- Tray clicks arrive at a hidden window on the Tk thread (class "ClawdPacerTray"). Left-click and
  "Show Clawd" call come_back + wave. WM_DISPLAYCHANGE calls come_back with no wave.
- Icon is drawn from the sprite (32x32 BGRA). If Explorer is not up yet, NIM_ADD retries every 2 s.
- Migration: quit the already-running Clawd once (Task Manager, or the new tray icon after restart)
  so this process replaces it. A second launch of an old build still only summons; it has no tray.

## [0.3.1] - 2026-10-14
- Files added: clawd_pacer/screen.py (point_on_a_monitor, work_area, corner_spot, is_lost),
  clawd_pacer/summon.py (SummonSignal: auto-reset named event "Local\ClawdPacerSummon"),
  tests/bugs/BUG-001-offscreen.test.py, docs/bugs/{log,BUG-001}.md
- Files changed: window.py (_place_bottom_right -> _place_in_corner using SPI_GETWORKAREA;
  new come_back(); _keep_on_screen loop every 2 s), app.py (App(summon) + _summon_loop every 500 ms),
  __main__.py (2nd launch fires the summon event before exiting).
- Lost = window centre not on any monitor (MonitorFromPoint, MONITOR_DEFAULTTONULL), so multi-monitor is fine.
- Process stays DPI-unaware; ctypes calls run in the same process so coordinates match Tk's.
- Migration: none. An already-running old Clawd must be quit once (Task Manager) to pick this up.

## [0.3.0] - 2026-10-05
- Files added: clawd_pacer/{install,platform_check,single_instance}.py, scripts/install.bat, .gitattributes,
  tests/unit/{install-helpers,platform-instance}.test.py
- Files changed: __main__.py (platform/tkinter guard, MessageBox under pythonw, InstanceLock), config.py
  (CREDENTIALS_PATH -> CLAUDE_DIR_DEFAULT + CREDENTIALS_FILE), credentials.py (credentials_path(env) honours
  CLAUDE_CONFIG_DIR; load_token(path=None)), usage_client.py (`seven_day: null` -> Pro/Max message),
  scripts/start-clawd.bat (relative to %~dp0, uses .venv), docs/README.md.
- Installer: venv.create(with_pip=False); Startup .lnk via PowerShell WScript.Shell (single-quote escaped);
  launch with DETACHED_PROCESS. Single instance: CreateMutexW("Local\ClawdPacerSingleInstance").
- Migration: run scripts\install.bat once; remove any manually copied start-clawd.bat from shell:startup.

## [0.2.0] - 2026-10-05
- Files added: clawd_pacer/{synth,sounds,player,quips,events,personality,animator,bubble}.py,
  tests/unit/{synth-wav,quips-pick,personality-events}.test.py
- Files changed: config.py (CHATTER_MINUTES, QUIET_HOURS, BUBBLE_SECONDS), status.py (Status gains
  used/target/room/day/resets_at + numbers()), sprite.py (body_pixels, pose_face, draw_clawd(pose=)),
  window.py (Callbacks dataclass replaces positional callbacks; bubble area; click-vs-drag poke; mute toggle),
  app.py (Personality + Player wiring, chatter loop every 30 s).
- Sounds: sine synth -> in-memory WAV -> winsound.PlaySound(SND_MEMORY) in a daemon thread. No sound files.
- Personality is pure (local datetimes + seeded Random passed in); events computed against last non-sleepy Status.
- Quips are ASCII-only (Tk 8.6 on Windows can't reliably render non-BMP emoji).

## [0.1.1] - 2026-10-05
- Files changed: scripts/start-clawd.cmd (removed), scripts/start-clawd.bat (added), clawd_pacer/__init__.py, docs/requirements.md
- Launcher used `%~dp0..` (breaks when copied elsewhere) and PATH `pythonw`; now absolute project path + `.venv\Scripts\pythonw.exe`.

## [0.1.0] - 2026-10-05
- Files changed: clawd_pacer/{__init__,__main__,config,pace,credentials,usage_client,status,sprite,window,app}.py,
  tests/unit/{pace-basic,usage-parse,status-build}.test.py, pytest.ini, scripts/start-clawd.cmd
- Data: GET https://api.anthropic.com/api/oauth/usage (header `anthropic-beta: oauth-2025-04-20`,
  Bearer token from ~/.claude/.credentials.json `claudeAiOauth.accessToken`). Uses `seven_day.utilization`
  and `seven_day.resets_at`; `five_hour.utilization` parsed but not yet shown.
- pace.target_pct(now, resets_at) = clamp(days since resets_at-7d, 0, 7) * 14.
- Fetch runs in a daemon thread; results passed to the Tk thread through queue.Queue (polled every 500 ms).
- No token refresh implemented on purpose (avoids racing Claude Code's own refresh).
