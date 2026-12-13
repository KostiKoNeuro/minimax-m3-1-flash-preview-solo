"""Win32 bits the Qt layer does not expose: taskbar geometry, idle detection,
and the layered-window extended styles used for click-through and topmost."""

import ctypes
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

# ------------------------------------------------------------------ constants
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008

GWL_EXSTYLE = -20

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
HWND_TOPMOST = -1

SPI_GETWORKAREA = 0x0030

# ------------------------------------------------------------------ structures
class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class APPBARDATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uCallbackMessage", wintypes.UINT),
        ("uEdge", wintypes.UINT),
        ("rc", wintypes.RECT),
        ("lParam", ctypes.c_longlong),
    ]


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


ABM_GETTASKBARPOS = 0x00000005
ABS_AUTOHIDE = 0x00000001

# shell32 only exports the undecorated name on some builds; ctypes appends the
# "W" suffix for us, so ask for it that way rather than hard-coding it.
SHAppBarMessage = shell32.SHAppBarMessage


def get_ex_style(hwnd):
    return user32.GetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE)


def set_ex_style(hwnd, style):
    return user32.SetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE, style)


def set_click_through(hwnd, enabled):
    """Toggle WS_EX_TRANSPARENT so mouse input passes to whatever is beneath.

    Toggled per-pixel from the cursor position rather than set once, so the
    hamster itself stays grabbable while the empty part of the window is
    transparent to the mouse.
    """
    style = get_ex_style(hwnd)
    changed = bool(style & WS_EX_TRANSPARENT) != enabled
    if changed:
        if enabled:
            set_ex_style(hwnd, style | WS_EX_TRANSPARENT)
        else:
            set_ex_style(hwnd, style & ~WS_EX_TRANSPARENT)
    return changed


def force_topmost(hwnd):
    user32.SetWindowPos(wintypes.HWND(hwnd), wintypes.HWND(HWND_TOPMOST), 0, 0, 0, 0,
                        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


def show_without_activating(hwnd):
    user32.ShowWindow(wintypes.HWND(hwnd), 5)  # SW_SHOWNOACTIVATE


def window_from_point(x, y):
    return user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))


# ------------------------------------------------------------------ taskbar
def taskbar_rect():
    """Bounding rect of the app bar in physical pixels, or None.

    Handles the taskbar docked on any edge, which is why we ask the shell
    instead of assuming it sits at the bottom.
    """
    data = APPBARDATA()
    data.cbSize = ctypes.sizeof(APPBARDATA)
    SHAppBarMessage(ABM_GETTASKBARPOS, ctypes.byref(data))
    if data.rc.right <= data.rc.left or data.rc.bottom <= data.rc.top:
        return None
    return data.rc


def taskbar_is_bottom():
    """True when the taskbar is docked along the bottom edge (the usual case).

    A bottom-docked taskbar spans the full screen width and is short; a
    side-docked one is tall and narrow.
    """
    rc = taskbar_rect()
    if rc is None:
        return True
    width = rc.right - rc.left
    height = rc.bottom - rc.top
    return width >= height


def monitor_work_area(hwnd_monitor=None):
    """Work area (screen minus taskbar) in physical pixels."""
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    mon = hwnd_monitor if hwnd_monitor else user32.MonitorFromPoint(wintypes.POINT(0, 0), 2)
    if not user32.GetMonitorInfoW(wintypes.HMONITOR(mon), ctypes.byref(mi)):
        return None
    return mi.rcWork


# ------------------------------------------------------------------ idle
def idle_ms():
    """Milliseconds since the last keyboard or mouse input anywhere in the system."""
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    return ctypes.windll.kernel32.GetTickCount() - info.dwTime


def get_cursor_pos():
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def window_rect(hwnd):
    r = wintypes.RECT()
    user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def is_focus_stolen_by_us(hwnd):
    return user32.GetForegroundWindow() == wintypes.HWND(hwnd)
