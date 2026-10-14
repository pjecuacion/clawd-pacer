"""Where Clawd may sit: the visible screen area, and spotting a lost window.

Windows only (ctypes). Uses the same coordinates as Tk inside this process,
and always asks Windows fresh, so a resolution or monitor change is seen.
"""
import ctypes
from ctypes import wintypes
from typing import Callable, Tuple

MONITOR_DEFAULTTONULL = 0
SPI_GETWORKAREA = 0x0030
MARGIN = 24

Area = Tuple[int, int, int, int]          # left, top, right, bottom


def point_on_a_monitor(x: int, y: int) -> bool:
    """True if this point is on any connected screen."""
    user32 = ctypes.windll.user32
    user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user32.MonitorFromPoint.restype = ctypes.c_void_p
    return bool(user32.MonitorFromPoint(wintypes.POINT(x, y), MONITOR_DEFAULTTONULL))


def work_area() -> Area:
    """Main screen minus the taskbar."""
    r = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


def corner_spot(area: Area, width: int, height: int,
                margin: int = MARGIN) -> Tuple[int, int]:
    """Top-left x, y that puts the window in the bottom-right corner of area."""
    left, top, right, bottom = area
    return max(left, right - width - margin), max(top, bottom - height - margin)


def is_lost(x: int, y: int, width: int, height: int,
            on_monitor: Callable[[int, int], bool] = point_on_a_monitor) -> bool:
    """Lost = the middle of the window is not on any screen."""
    return not on_monitor(x + width // 2, y + height // 2)
