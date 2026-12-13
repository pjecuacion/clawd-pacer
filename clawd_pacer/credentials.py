"""Read the Claude Code login token from disk. Never logs or prints it."""
import json
import os
import time
from typing import Mapping, Optional

from clawd_pacer.config import CLAUDE_DIR_DEFAULT, CREDENTIALS_FILE

FULL_LOGIN_HINT = "Login ran out - run `claude auth login` in a terminal"


class CredentialsError(Exception):
    """Token missing, unreadable, or expired."""


class LoginExpired(CredentialsError):
    """The short-lived login key ran out, but the refresh key can still renew it."""


def credentials_path(env: Mapping[str, str] = os.environ) -> str:
    """Where Claude Code keeps its login (respects CLAUDE_CONFIG_DIR)."""
    folder = env.get("CLAUDE_CONFIG_DIR") or CLAUDE_DIR_DEFAULT
    return os.path.join(os.path.expanduser(folder), CREDENTIALS_FILE)


def is_expired(expires_at_ms, now_ms: float) -> bool:
    """True if the token has an expiry time that is already in the past."""
    return expires_at_ms is not None and expires_at_ms <= now_ms


def load_token(path: Optional[str] = None, now_ms: Optional[float] = None) -> str:
    """Return the access token, or raise CredentialsError with a friendly hint.

    LoginExpired means a renewal could help; a run-out refresh key needs a full login.
    """
    try:
        with open(path or credentials_path(), encoding="utf-8") as f:
            oauth = json.load(f)["claudeAiOauth"]
        token = oauth["accessToken"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise CredentialsError("Log into Claude Code with your Pro/Max account") from e
    now = time.time() * 1000 if now_ms is None else now_ms
    if is_expired(oauth.get("refreshTokenExpiresAt"), now):
        raise CredentialsError(FULL_LOGIN_HINT)
    if is_expired(oauth.get("expiresAt"), now):
        raise LoginExpired("Login expired - renewing...")
    return token
