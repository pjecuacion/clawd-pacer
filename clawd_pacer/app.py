"""Wires everything: fetch in a background thread, react on the UI thread."""
import queue
import random
import threading
import tkinter as tk
from datetime import datetime, timezone

from clawd_pacer.config import POLL_SECONDS
from clawd_pacer.credentials import CredentialsError
from clawd_pacer.personality import Action, Personality
from clawd_pacer.player import Player
from clawd_pacer.renew import Renewer
from clawd_pacer.status import Status, build_status, error_status
from clawd_pacer.summon import SummonSignal
from clawd_pacer.tray import TrayActions, TrayIcon
from clawd_pacer.usage_client import UsageError, fetch_usage
from clawd_pacer.window import Callbacks, PetWindow

CHATTER_CHECK_MS = 30_000
SUMMON_CHECK_MS = 500
EVENT_GAP_MS = 3_500     # space out several reactions so each can be read


def get_status(renewer: Renewer) -> Status:
    """One full check: token (renewed if it ran out) -> server -> status. Never raises."""
    try:
        usage = fetch_usage(renewer.fresh_token())
    except (CredentialsError, UsageError) as e:
        return error_status(str(e))
    return build_status(usage, datetime.now(timezone.utc))


class App:
    def __init__(self, summon: SummonSignal):
        rng = random.Random()
        self.summon = summon
        self.renewer = Renewer()
        self.root = tk.Tk()
        self.results: "queue.Queue[Status]" = queue.Queue()
        self.personality = Personality(rng)
        self.player = Player(rng)
        self.window = PetWindow(self.root, Callbacks(
            refresh=self.refresh, quit=self.root.destroy,
            poke=lambda: self._do(self.personality.poke()),
            mute=self._set_mute))
        self.tray = TrayIcon(self.root.after, TrayActions(
            show=self._bring_back, refresh=self.refresh,
            toggle_mute=self._toggle_mute, is_muted=lambda: self.player.muted,
            quit=self.root.destroy, display_changed=self.window.come_back))
        self._apply_status(error_status("checking..."))

    def refresh(self) -> None:
        threading.Thread(target=lambda: self.results.put(get_status(self.renewer)),
                         daemon=True).start()

    def _set_mute(self, muted: bool) -> None:
        self.player.muted = muted
        self.window.muted.set(muted)

    def _toggle_mute(self) -> None:
        self._set_mute(not self.player.muted)

    def _bring_back(self) -> None:
        """Corner, front, and a wave — from the tray icon or a second launch."""
        self.window.come_back()
        self.window.act("Here I am!", "wave")

    def _apply_status(self, status: Status) -> None:
        self.window.show(status)
        self.tray.set_tip(f"Clawd Pacer — {status.line1}")

    def _do(self, action: Action) -> None:
        self.window.act(action.text, action.pose)
        if action.sound:
            self.player.play(action.sound)

    def _poll_loop(self) -> None:
        self.refresh()
        self.root.after(POLL_SECONDS * 1000, self._poll_loop)

    def _chatter_loop(self) -> None:
        action = self.personality.tick(datetime.now())
        if action:
            self._do(action)
        self.root.after(CHATTER_CHECK_MS, self._chatter_loop)

    def _drain(self) -> None:
        while not self.results.empty():
            status = self.results.get()
            self._apply_status(status)
            actions = self.personality.on_status(status, datetime.now())
            for i, action in enumerate(actions):
                self.root.after(i * EVENT_GAP_MS, self._do, action)
        self.root.after(500, self._drain)

    def _tray_loop(self) -> None:
        """Pick up tray clicks. Windows delivers them off Tk's own callback path."""
        self.tray.flush()
        self.root.after(100, self._tray_loop)

    def _summon_loop(self) -> None:
        """start-clawd.bat was run again: come back into view and wave."""
        if self.summon.was_fired():
            self._bring_back()
        self.root.after(SUMMON_CHECK_MS, self._summon_loop)

    def run(self) -> None:
        self.tray.add()
        self._tray_loop()
        self._summon_loop()
        self._poll_loop()
        self._chatter_loop()
        self._drain()
        try:
            self.root.mainloop()
        finally:
            self.tray.remove()
