"""
Purpose: check the small helpers behind login renewal.
Expected: Claude session settings are stripped from the environment passed to `claude`;
          `find_claude` falls back to the usual install folder; the real runner hides the
          console window and never raises on timeout or a missing program.
Related: BUG-003 (docs/bugs/BUG-003.md).
Preconditions: none. Fake environments and a fake subprocess function; nothing is run.
"""
import subprocess

from clawd_pacer.renew import clean_env, find_claude, run_quietly


def test_clean_env_strips_claude_settings_only():
    env = {"PATH": "p", "USERPROFILE": "u", "CLAUDECODE": "1", "CLAUDE_CODE_X": "y",
           "ANTHROPIC_BASE_URL": "z", "USE_LOCAL_OAUTH": "1", "USE_STAGING_OAUTH": "1"}
    assert clean_env(env) == {"PATH": "p", "USERPROFILE": "u"}


def test_find_claude_uses_path_then_local_bin(tmp_path):
    assert find_claude(which=lambda name, path=None: "C:/x/claude.exe", home=str(tmp_path)) == "C:/x/claude.exe"
    assert find_claude(which=lambda name, path=None: None, home=str(tmp_path)) is None
    exe = tmp_path / ".local" / "bin" / "claude.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    assert find_claude(which=lambda name, path=None: None, home=str(tmp_path)) == str(exe)


def test_run_quietly_hides_window_and_swallows_errors():
    seen = {}

    def fake_run(args, **kw):
        seen.update(kw)
        raise subprocess.TimeoutExpired(args, kw["timeout"])

    run_quietly(["claude.exe", "doctor"], {"PATH": "p"}, run=fake_run)
    assert seen["stdin"] == subprocess.DEVNULL and seen["timeout"] == 60
    assert seen["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)

    def missing(args, **kw):
        raise OSError("not found")

    run_quietly(["claude.exe", "doctor"], {}, run=missing)     # must not raise
