"""Renew an expired login by letting Claude Code do it (BUG-003).

Only the terminal `claude` program renews the key in the login file. Running
`claude doctor` makes it do that, with no chat and no usage (lessons.md, 2026-12-13).
Clawd never writes the file itself: Claude Code swaps the refresh key on every
renewal, so two writers could log the user out.
"""
import os
import shutil
import subprocess
import threading
import time
from typing import Callable, Dict, List, Mapping, Optional

from clawd_pacer.credentials import LoginExpired, credentials_path, load_token

DOCTOR_TIMEOUT = 60
NO_RENEW_HINT = "Login expired - run `claude` in a terminal to wake me"
_CLAUDE_VARS = ("CLAUDE", "ANTHROPIC", "USE_LOCAL_OAUTH", "USE_STAGING_OAUTH")

Runner = Callable[[List[str], Dict[str, str]], None]


def clean_env(env: Mapping[str, str]) -> Dict[str, str]:
    """Drop Claude session settings so `claude` acts as if started by the user."""
    return {k: v for k, v in env.items() if not k.startswith(_CLAUDE_VARS)}


def find_claude(which=shutil.which, home: Optional[str] = None) -> Optional[str]:
    """The `claude` program on PATH, else the usual native install folder."""
    found = which("claude")
    if found:
        return found
    exe = os.path.join(home or os.path.expanduser("~"), ".local", "bin", "claude.exe")
    return exe if os.path.isfile(exe) else None


def run_quietly(args: List[str], env: Dict[str, str], run=subprocess.run) -> None:
    """Run with no console window and no input; a hang or a missing program is not an error."""
    try:
        run(args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=DOCTOR_TIMEOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        pass


class Renewer:
    """Hands out a working login key, renewing it through `claude doctor` when it ran out."""

    def __init__(self, path: Optional[str] = None, runner: Runner = run_quietly,
                 now_ms: Callable[[], float] = lambda: time.time() * 1000,
                 claude: Optional[str] = "find"):
        self.path = path or credentials_path()
        self.runner, self.now_ms = runner, now_ms
        self.claude = find_claude() if claude == "find" else claude
        self._lock = threading.Lock()      # a right-click Refresh may race the 5-minute poll
        self._gave_up_at: Optional[int] = None

    def fresh_token(self) -> str:
        """Raise CredentialsError (with a hint) if no working key can be had."""
        with self._lock:
            try:
                return load_token(self.path, self.now_ms())
            except LoginExpired:
                if not self.claude or self._gave_up_at == self._file_stamp():
                    raise LoginExpired(NO_RENEW_HINT) from None
            self.runner([self.claude, "doctor"], clean_env(os.environ))
            try:
                return load_token(self.path, self.now_ms())
            except LoginExpired:
                self._gave_up_at = self._file_stamp()   # wait for the file to change
                raise LoginExpired(NO_RENEW_HINT) from None

    def _file_stamp(self) -> Optional[int]:
        try:
            return os.stat(self.path).st_mtime_ns
        except OSError:
            return None
