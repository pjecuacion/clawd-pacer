"""
Purpose: Clawd must renew an expired login by itself, so desktop-app-only users do not get
         stuck with "Login expired" (BUG-003).
Expected: an expired login key makes Clawd run `claude doctor` once and use the new key;
          a fresh key runs nothing; a failed renewal is not retried until the file changes;
          a run-out refresh key asks for `claude auth login` without running anything;
          no message ever contains key text.
Related: BUG-003 (docs/bugs/BUG-003.md), lessons.md 2026-12-13 (step 0).
Preconditions: none. Temp files, fake command runner, fixed clock, no network, no real `claude`.
"""
import json
import os

import pytest

from clawd_pacer.credentials import CredentialsError
from clawd_pacer.renew import Renewer

NOW = 1_800_000_000_000          # fixed clock (ms)
HOUR = 3_600_000


def write_login(path, token, expires, refresh_expires=NOW + 10 * HOUR, bump=0):
    data = {"claudeAiOauth": {"accessToken": token, "refreshToken": "r-" + token,
                              "expiresAt": expires, "refreshTokenExpiresAt": refresh_expires},
            "mcpOAuth": {"keep": "me"}}
    path.write_text(json.dumps(data), encoding="utf-8")
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + bump))


class FakeClaude:
    """Stands in for `claude doctor`: optionally rewrites the file like Claude Code does."""

    def __init__(self, path, renews=True):
        self.path, self.renews, self.calls = path, renews, []

    def __call__(self, args, env):
        self.calls.append((args, env))
        if self.renews:
            write_login(self.path, "new-key", NOW + 8 * HOUR, bump=1_000_000)


@pytest.fixture
def login(tmp_path):
    return tmp_path / ".credentials.json"


def make(login, fake):
    return Renewer(str(login), runner=fake, now_ms=lambda: NOW, claude="claude.exe")


def test_fresh_key_runs_nothing(login):
    write_login(login, "old-key", NOW + HOUR)
    fake = FakeClaude(login)
    assert make(login, fake).fresh_token() == "old-key"
    assert fake.calls == []


def test_expired_key_is_renewed_once_with_doctor(login):
    write_login(login, "old-key", NOW - HOUR)
    fake = FakeClaude(login)
    assert make(login, fake).fresh_token() == "new-key"
    (args, env), = fake.calls
    assert args == ["claude.exe", "doctor"]
    assert not any(k.startswith(("CLAUDE", "ANTHROPIC")) for k in env)


def test_failed_renewal_is_not_retried_until_file_changes(login):
    write_login(login, "old-key", NOW - HOUR)
    fake = FakeClaude(login, renews=False)
    r = make(login, fake)
    for _ in range(3):
        with pytest.raises(CredentialsError, match="run `claude` in a terminal"):
            r.fresh_token()
    assert len(fake.calls) == 1                      # no retry storm
    write_login(login, "old-key", NOW - HOUR, bump=5_000_000)   # something touched the file
    with pytest.raises(CredentialsError):
        r.fresh_token()
    assert len(fake.calls) == 2


def test_run_out_refresh_key_asks_for_full_login(login):
    write_login(login, "old-key", NOW - HOUR, refresh_expires=NOW - 1)
    fake = FakeClaude(login)
    with pytest.raises(CredentialsError, match="claude auth login"):
        make(login, fake).fresh_token()
    assert fake.calls == []


def test_no_claude_program_gives_plain_hint(login):
    write_login(login, "old-key", NOW - HOUR)
    r = Renewer(str(login), runner=FakeClaude(login), now_ms=lambda: NOW, claude=None)
    with pytest.raises(CredentialsError, match="run `claude` in a terminal"):
        r.fresh_token()


def test_messages_never_contain_keys(login):
    write_login(login, "secret-key", NOW - HOUR, refresh_expires=NOW - 1)
    with pytest.raises(CredentialsError) as e:
        make(login, FakeClaude(login)).fresh_token()
    assert "secret" not in str(e.value)
