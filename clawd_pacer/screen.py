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


GA_ROOT = 2
MIN_SIDE = 20          # smaller than this, the pet cannot be seen or grabbed
HWND_TOPMOST = -1
SWP_SHOWWINDOW = 0x0040
SWP_NOACTIVATE = 0x0010


def toplevel_hwnd(tk_id: int) -> int:
    """Real top-level window for a Tk id (overrideredirect windows have no parent)."""
    user32 = ctypes.windll.user32
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetAncestor.restype = wintypes.HWND
    found = user32.GetAncestor(wintypes.HWND(tk_id), GA_ROOT)
    return int(found or 0) or int(tk_id)


def window_box(hwnd: int):
    """(visible, x, y, width, height) from Windows itself, or None.

    Tk's own x/y can stay stale after a resolution change. The real rect cannot.
    """
    if not hwnd:
        return None
    user32 = ctypes.windll.user32
    user32.IsWindow.argtypes = [wintypes.HWND]
    user32.IsWindow.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    handle = wintypes.HWND(hwnd)
    if not user32.IsWindow(handle):
        return None
    rect = wintypes.RECT()
    if not user32.GetWindowRect(handle, ctypes.byref(rect)):
        return None
    return (bool(user32.IsWindowVisible(handle)), int(rect.left), int(rect.top),
            int(rect.right - rect.left), int(rect.bottom - rect.top))


def should_rescue(visible: bool, x: int, y: int, width: int, height: int,
                  on_monitor: Callable[[int, int], bool] = point_on_a_monitor) -> bool:
    """True when the user would not be able to see or grab this window."""
    if not visible or width < MIN_SIDE or height < MIN_SIDE:
        return True
    return is_lost(x, y, width, height, on_monitor)


def place_topmost(hwnd: int, x: int, y: int, width: int, height: int) -> None:
    """Move the real window (not only Tk's copy of the position) and keep it on top."""
    if not hwnd:
        return
    user32 = ctypes.windll.user32
    user32.SetWindowPos.argtypes = [
        wintypes.HWND, ctypes.c_void_p,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT,
    ]
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.SetWindowPos(wintypes.HWND(hwnd), ctypes.c_void_p(HWND_TOPMOST),
                        int(x), int(y), int(width), int(height),
                        SWP_SHOWWINDOW | SWP_NOACTIVATE)
