"""System-tray icon so Clawd can always be called back onto the screen.

Windows only (ctypes). No extra packages. The icon lives in the notification
area (the ^ panel by the clock). Left-click or "Show Clawd" jumps the pet to
the bottom-right corner. A hidden window on this thread receives the clicks;
Tk's main loop already pumps that queue.
"""
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable, Optional

from clawd_pacer.sprite import COLS, ROWS, body_pixels, face_pixels

WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B
WM_DISPLAYCHANGE = 0x007E
WM_NULL = 0x0000
NIN_SELECT = 0x0400          # WM_USER + 0, sent if the tray icon version is new
WM_TRAY = 0x8001             # WM_APP + 1, our private click message

NIM_ADD, NIM_MODIFY, NIM_DELETE = 0x0, 0x1, 0x2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 0x1, 0x2, 0x4
MF_STRING, MF_CHECKED, MF_SEPARATOR = 0x0, 0x8, 0x800
TPM_RETURNCMD, TPM_NONOTIFY, TPM_BOTTOMALIGN = 0x100, 0x80, 0x20
IDI_APPLICATION = 32512
ERROR_CLASS_ALREADY_EXISTS = 1410
CLASS_NAME = "ClawdPacerTray"
ICON_ID = 1
ICON_PX = 32
TIP_MAX = 127

SHOW, REFRESH, MUTE, QUIT = 1, 2, 3, 4

ORANGE = (0xD9, 0x77, 0x57)
TILE = (0x2B, 0x25, 0x22)     # same brown as the info panel, so the tray tile reads as Clawd
TILE_RADIUS = 7

LRESULT = wintypes.LPARAM
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                             wintypes.WPARAM, wintypes.LPARAM)


@dataclass(frozen=True)
class TrayActions:
    show: Callable[[], None]
    refresh: Callable[[], None]
    toggle_mute: Callable[[], None]
    is_muted: Callable[[], bool]
    quit: Callable[[], None]
    display_changed: Callable[[], None]


def click_action(mouse_msg: int) -> Optional[str]:
    """What a tray click means: 'show', 'menu', or None for noise like mouse-move."""
    code = int(mouse_msg) & 0xFFFFFFFF
    if code in (WM_LBUTTONUP, WM_LBUTTONDBLCLK, NIN_SELECT):
        return "show"
    if code in (WM_RBUTTONUP, WM_CONTEXTMENU):
        return "menu"
    return None


def note_from_message(msg: int, lparam: int) -> Optional[str]:
    """'show', 'menu', or 'display'. None if this message is not ours."""
    if msg == WM_DISPLAYCHANGE:
        return "display"
    if msg == WM_TRAY:
        return click_action(lparam)
    return None


def menu_entries(muted: bool):
    """(id, label or None, flags) top to bottom. id 0 is the separator."""
    mute_flags = MF_STRING | (MF_CHECKED if muted else 0)
    return [
        (SHOW, "Show Clawd", MF_STRING),
        (REFRESH, "Refresh now", MF_STRING),
        (MUTE, "Mute sounds", mute_flags),
        (0, None, MF_SEPARATOR),
        (QUIT, "Quit", MF_STRING),
    ]


def run_command(cmd: int, *, show: Callable[[], None], refresh: Callable[[], None],
                toggle_mute: Callable[[], None], quit: Callable[[], None]) -> bool:
    """Carry out one tray-menu choice. False when the menu was dismissed."""
    action = {SHOW: show, REFRESH: refresh, MUTE: toggle_mute, QUIT: quit}.get(cmd)
    if action is None:
        return False
    action()
    return True


def _rgb_of(hex_color: str):
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def icon_rgba(size: int = ICON_PX) -> bytes:
    """Top-down BGRA bytes: orange Clawd on a dark rounded tile."""
    px = max(1, min((size - 8) // COLS, (size - 8) // ROWS))
    x0 = (size - COLS * px) // 2
    y0 = (size - ROWS * px) // 2
    buf = bytearray(size * size * 4)

    def put(x: int, y: int, rgb) -> None:
        if 0 <= x < size and 0 <= y < size:
            i = (y * size + x) * 4
            r, g, b = rgb
            buf[i:i + 4] = bytes((b, g, r, 255))

    def cell(col: int, row: int, rgb) -> None:
        for dy in range(px):
            for dx in range(px):
                put(x0 + col * px + dx, y0 + row * px + dy, rgb)

    radius = max(2, size // TILE_RADIUS)
    for y in range(size):
        for x in range(size):
            if _in_round_rect(x, y, size, radius):
                put(x, y, TILE)
    for row, col in body_pixels("idle"):
        cell(col, row, ORANGE)
    for row, col, color in face_pixels("ok"):
        cell(col, row, _rgb_of(color))
    return bytes(buf)


def _in_round_rect(x: int, y: int, size: int, radius: int) -> bool:
    """True when this pixel sits inside a rounded square (corners stay clear)."""
    if radius <= x < size - radius or radius <= y < size - radius:
        return True
    left = radius if x < radius else size - radius - 1
    top = radius if y < radius else size - radius - 1
    return (x - left) * (x - left) + (y - top) * (y - top) <= radius * radius


def _hwnd_key(hwnd) -> int:
    value = int(hwnd or 0)
    if value < 0:                       # sign-extended pointer
        value &= (1 << (8 * ctypes.sizeof(ctypes.c_void_p))) - 1
    return value


class _NotifyIconData(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
    ]


class _WndClass(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _IconInfo(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


_user32 = ctypes.WinDLL("user32", use_last_error=True)
_shell32 = ctypes.WinDLL("shell32", use_last_error=True)
_gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.DefWindowProcW.restype = LRESULT
_user32.RegisterClassW.argtypes = [ctypes.POINTER(_WndClass)]
_user32.RegisterClassW.restype = wintypes.ATOM
_user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
_user32.CreateWindowExW.restype = wintypes.HWND
_user32.DestroyWindow.argtypes = [wintypes.HWND]
_user32.DestroyWindow.restype = wintypes.BOOL
_user32.DestroyIcon.argtypes = [wintypes.HICON]
_user32.DestroyIcon.restype = wintypes.BOOL
_user32.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
_user32.LoadIconW.restype = wintypes.HICON
_user32.CreatePopupMenu.restype = wintypes.HMENU
_user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
_user32.AppendMenuW.restype = wintypes.BOOL
_user32.TrackPopupMenu.argtypes = [
    wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, wintypes.HWND, ctypes.c_void_p,
]
_user32.TrackPopupMenu.restype = wintypes.UINT
_user32.DestroyMenu.argtypes = [wintypes.HMENU]
_user32.DestroyMenu.restype = wintypes.BOOL
_user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
_user32.GetCursorPos.restype = wintypes.BOOL
_user32.SetForegroundWindow.argtypes = [wintypes.HWND]
_user32.SetForegroundWindow.restype = wintypes.BOOL
_user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
_user32.keybd_event.restype = None
VK_MENU = 0x12
KEYEVENTF_KEYUP = 0x0002
_user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.PostMessageW.restype = wintypes.BOOL
_user32.GetDC.argtypes = [wintypes.HWND]
_user32.GetDC.restype = wintypes.HDC
_user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_user32.ReleaseDC.restype = ctypes.c_int
_user32.CreateIconIndirect.argtypes = [ctypes.POINTER(_IconInfo)]
_user32.CreateIconIndirect.restype = wintypes.HICON
_shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(_NotifyIconData)]
_shell32.Shell_NotifyIconW.restype = wintypes.BOOL
_gdi32.CreateDIBSection.argtypes = [
    wintypes.HDC, ctypes.POINTER(_BitmapInfoHeader), wintypes.UINT,
    ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
]
_gdi32.CreateDIBSection.restype = wintypes.HBITMAP
_gdi32.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.UINT,
                                wintypes.UINT, ctypes.c_void_p]
_gdi32.CreateBitmap.restype = wintypes.HBITMAP
_gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi32.DeleteObject.restype = wintypes.BOOL
_kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
_kernel32.GetModuleHandleW.restype = wintypes.HINSTANCE

# hwnd key -> TrayIcon. The window procedure is module-level so Windows can call it.
_trays: dict = {}


def _wndproc(hwnd, msg, wparam, lparam):
    tray = _trays.get(_hwnd_key(hwnd))
    if tray is not None:
        try:
            if tray._on_message(int(msg), int(lparam)):
                return 0
        except Exception:
            return 0
    return _user32.DefWindowProcW(hwnd, msg, wparam, lparam)


_WNDPROC_REF = WNDPROC(_wndproc)   # must stay alive for as long as the class exists


def _make_icon(size: int = ICON_PX):
    """HICON of Clawd, or the generic app icon if the drawing fails. (handle, owned)."""
    raw = icon_rgba(size)
    header = _BitmapInfoHeader()
    header.biSize = ctypes.sizeof(_BitmapInfoHeader)
    header.biWidth = size
    header.biHeight = -size          # top-down, matches icon_rgba
    header.biPlanes = 1
    header.biBitCount = 32
    bits = ctypes.c_void_p()
    hdc = _user32.GetDC(None)
    color = _gdi32.CreateDIBSection(hdc, ctypes.byref(header), 0,
                                    ctypes.byref(bits), None, 0)
    _user32.ReleaseDC(None, hdc)
    if not color or not bits:
        return _user32.LoadIconW(None, IDI_APPLICATION), False
    ctypes.memmove(bits, raw, len(raw))
    stride = ((size + 15) // 16) * 2
    mask = _gdi32.CreateBitmap(size, size, 1, 1, ctypes.create_string_buffer(stride * size))
    info = _IconInfo(True, 0, 0, mask, color)
    icon = _user32.CreateIconIndirect(ctypes.byref(info))
    _gdi32.DeleteObject(color)
    if mask:
        _gdi32.DeleteObject(mask)
    if not icon:
        return _user32.LoadIconW(None, IDI_APPLICATION), False
    return icon, True


class TrayIcon:
    """One notification-area icon. add() before mainloop, remove() after it."""

    def __init__(self, after: Callable, actions: TrayActions):
        self._after = after
        self._actions = actions
        self._hwnd = 0
        self._icon = None
        self._icon_owned = False
        self._added = False
        self._pending: list = []
        self._tip = "Clawd Pacer — click to show"

    def set_tip(self, text: str) -> None:
        self._tip = (text or "Clawd Pacer")[:TIP_MAX]
        if self._added:
            self._notify(NIM_MODIFY, NIF_TIP)

    def add(self) -> bool:
        """Put the icon in the tray. Retries for a bit if Explorer is not up yet."""
        if not self._hwnd and not self._open():
            return False
        if self._notify(NIM_ADD, NIF_MESSAGE | NIF_ICON | NIF_TIP):
            self._added = True
            return True
        self._later(2000, lambda: self._retry(14))
        return False

    def remove(self) -> None:
        """Take the icon down. Safe to call twice."""
        hwnd, self._hwnd = self._hwnd, 0
        _trays.pop(_hwnd_key(hwnd), None)
        if self._added and hwnd:
            self._notify(NIM_DELETE, 0, hwnd)
            self._added = False
        if self._icon_owned and self._icon:
            _user32.DestroyIcon(self._icon)
        self._icon = None
        self._icon_owned = False
        if hwnd:
            _user32.DestroyWindow(hwnd)

    def _open(self) -> bool:
        wc = _WndClass()
        wc.lpfnWndProc = _WNDPROC_REF
        wc.hInstance = _kernel32.GetModuleHandleW(None)
        wc.lpszClassName = CLASS_NAME
        atom = _user32.RegisterClassW(ctypes.byref(wc))
        if not atom and ctypes.get_last_error() != ERROR_CLASS_ALREADY_EXISTS:
            return False
        hwnd = _user32.CreateWindowExW(
            0, CLASS_NAME, "Clawd Pacer", 0, 0, 0, 0, 0, None, None, wc.hInstance, None)
        self._hwnd = _hwnd_key(hwnd)
        if not self._hwnd:
            return False
        _trays[self._hwnd] = self
        self._icon, self._icon_owned = _make_icon()
        return True

    def _retry(self, left: int) -> None:
        if self._added or not self._hwnd:
            return
        if self._notify(NIM_ADD, NIF_MESSAGE | NIF_ICON | NIF_TIP):
            self._added = True
            return
        if left > 0:
            self._later(2000, lambda n=left - 1: self._retry(n))

    def _notify(self, action: int, flags: int, hwnd: int = 0) -> bool:
        nid = _NotifyIconData()
        nid.cbSize = ctypes.sizeof(_NotifyIconData)
        nid.hWnd = hwnd or self._hwnd
        nid.uID = ICON_ID
        nid.uFlags = flags
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = self._icon
        nid.szTip = self._tip
        return bool(_shell32.Shell_NotifyIconW(action, ctypes.byref(nid)))

    def _on_message(self, msg: int, lparam: int) -> bool:
        # Only queue here. Calling Tk from this Windows callback deadlocks the UI thread.
        note = note_from_message(msg, lparam)
        if note is None:
            return False
        self._pending.append(note)
        return True

    def flush(self) -> None:
        """Run queued clicks. Call from the Tk thread (a timer), never from the callback."""
        pending, self._pending = self._pending, []
        showed = False
        for note in pending:
            if note == "show":
                if showed:
                    continue
                showed = True
                self._actions.show()
            elif note == "menu":
                self._choose()
            elif note == "display":
                self._actions.display_changed()

    def _choose(self) -> None:
        cmd = self._popup()
        run_command(cmd, show=self._actions.show, refresh=self._actions.refresh,
                    toggle_mute=self._actions.toggle_mute, quit=self._actions.quit)

    def _popup(self) -> int:
        if not self._hwnd:
            return 0
        menu = _user32.CreatePopupMenu()
        try:
            for ident, label, flags in menu_entries(self._actions.is_muted()):
                _user32.AppendMenuW(menu, flags, ident, label)
            pt = wintypes.POINT()
            _user32.GetCursorPos(ctypes.byref(pt))
            # Explorer keeps the foreground after a tray click, and then this menu
            # flashes and ignores the next click. A tap of Alt lets us take it.
            _user32.keybd_event(VK_MENU, 0, 0, 0)
            _user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
            _user32.SetForegroundWindow(self._hwnd)
            cmd = _user32.TrackPopupMenu(
                menu, TPM_RETURNCMD | TPM_NONOTIFY | TPM_BOTTOMALIGN,
                int(pt.x), int(pt.y), 0, self._hwnd, None)
            _user32.PostMessageW(self._hwnd, WM_NULL, 0, 0)
            return int(cmd or 0)
        finally:
            if menu:
                _user32.DestroyMenu(menu)

    def _later(self, ms: int, fn: Callable[[], None]) -> None:
        if not self._hwnd:
            return
        try:
            self._after(ms, fn)
        except Exception:
            return
