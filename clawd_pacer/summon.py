"""Let a second launch tell the running Clawd to come back into view.

Uses a Windows named event: the new launch sets it, the running Clawd checks it.
"""
import ctypes
from ctypes import wintypes

DEFAULT_NAME = "Local\\ClawdPacerSummon"
WAIT_OBJECT_0 = 0


class SummonSignal:
    """Auto-reset: each fire() is seen by exactly one was_fired() call."""

    def __init__(self, name: str = DEFAULT_NAME):
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL,
                                   wintypes.BOOL, wintypes.LPCWSTR]
        k.CreateEventW.restype = ctypes.c_void_p
        k.SetEvent.argtypes = [ctypes.c_void_p]
        k.WaitForSingleObject.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        k.WaitForSingleObject.restype = wintypes.DWORD
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        self._kernel32 = k
        self._handle = k.CreateEventW(None, False, False, name)

    def fire(self) -> None:
        self._kernel32.SetEvent(self._handle)

    def was_fired(self) -> bool:
        return self._kernel32.WaitForSingleObject(self._handle, 0) == WAIT_OBJECT_0

    def release(self) -> None:
        if self._handle:
            self._kernel32.CloseHandle(self._handle)
            self._handle = None
