"""Real-input helpers for testing the pet on the actual desktop.

Uses SendInput so that Windows counts the events as genuine user activity,
which is the only way to exercise GetLastInputInfo and drag/throw.
"""

import ctypes
import ctypes.wintypes as w
import time

user32 = ctypes.windll.user32

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_MOVE, MOUSEEVENTF_ABSOLUTE = 0x0001, 0x8000
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
MOUSEEVENTF_VIRTUALDESK = 0x4000
KEYEVENTF_KEYUP = 0x0002


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("mouseData", w.DWORD),
                ("dwFlags", w.DWORD), ("time", w.DWORD),
                ("dwExtraInfo", ctypes.c_void_p)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD),
                ("time", w.DWORD), ("dwExtraInfo", ctypes.c_void_p)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", w.DWORD), ("u", _U)]


def _send(*inputs):
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _abs(x, y):
    vx = user32.GetSystemMetrics(76)      # SM_XVIRTUALSCREEN
    vy = user32.GetSystemMetrics(77)      # SM_YVIRTUALSCREEN
    vw = user32.GetSystemMetrics(78) or user32.GetSystemMetrics(0)
    vh = user32.GetSystemMetrics(79) or user32.GetSystemMetrics(1)
    return (int((x - vx) * 65535 / max(1, vw - 1)),
            int((y - vy) * 65535 / max(1, vh - 1)))


def move(x, y):
    """Put the real cursor at (x, y) screen pixels.

    Uses SetCursorPos: the exact-pixel control matters more here than having
    the move itself count as user input, because GetLastInputInfo is reset
    separately by make_alive().
    """
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.01)


def button(down=True):
    flags = MOUSEEVENTF_LEFTDOWN if down else MOUSEEVENTF_LEFTUP
    _send(INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(0, 0, 0, flags, 0, None)))


def click(x=None, y=None, hold=0.05):
    if x is not None:
        move(x, y)
        time.sleep(0.03)
    button(True)
    time.sleep(hold)
    button(False)


def drag(path, step_delay=0.02, release=True):
    """Press at path[0], move through the rest, release at the end."""
    move(*path[0])
    time.sleep(0.05)
    button(True)
    for p in path[1:]:
        move(*p)
        time.sleep(step_delay)
    if release:
        button(False)


def tap_key(vk=0x78):     # F24 - bound by nothing on a normal desktop
    _send(INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(vk, 0, 0, 0, None)),
          INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, None)))


def make_alive():
    """Reset the system idle timer with a harmless key press."""
    tap_key()


def foreground():
    h = user32.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(h, buf, 256)
    return h, buf.value


def window_from_point(x, y):
    return user32.WindowFromPoint(w.POINT(int(x), int(y)))


def class_of(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def title_of(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def find_windows_for_pid(pid):
    out = []
    EnumProc = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    def cb(hwnd, _l):
        p = w.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            out.append(hwnd)
        return True

    user32.EnumWindows(EnumProc(cb), 0)
    return out


def set_clipboard(text):
    """Put text on the real clipboard (CF_UNICODETEXT)."""
    GMEM_MOVEABLE = 0x0002
    CF_UNICODETEXT = 13
    k32 = ctypes.windll.kernel32
    u32 = ctypes.windll.user32
    u32.OpenClipboard(None)
    try:
        u32.EmptyClipboard()
        data = text + "\0"
        size = len(data) * 2
        k32.GlobalAlloc.restype = ctypes.c_void_p
        k32.GlobalLock.restype = ctypes.c_void_p
        handle = k32.GlobalAlloc(GMEM_MOVEABLE, size)
        ptr = k32.GlobalLock(ctypes.c_void_p(handle))
        ctypes.memmove(ptr, ctypes.c_wchar_p(data), size)
        k32.GlobalUnlock(ctypes.c_void_p(handle))
        u32.SetClipboardData(CF_UNICODETEXT, ctypes.c_void_p(handle))
    finally:
        u32.CloseClipboard()


def rect_of(hwnd):
    r = w.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def process_cpu_seconds(pid):
    """CPU time used by a process, in seconds."""
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.GetProcessTimes.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.c_void_p]
    FILETIME = ctypes.wintypes.FILETIME

    class PROCESS_TIMES(ctypes.Structure):
        _fields_ = [("Creation", FILETIME), ("Exit", FILETIME),
                    ("Kernel", FILETIME), ("User", FILETIME)]

    h = k32.OpenProcess(0x1000, False, pid)     # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    # GetProcessTimes on this build faults if any of the out-pointers is NULL,
    # so give it four real buffers.
    pt = PROCESS_TIMES()
    creation, exit_, kernel, user = (FILETIME() for _ in range(4))
    ok = k32.GetProcessTimes(h, ctypes.byref(creation), ctypes.byref(exit_),
                             ctypes.byref(kernel), ctypes.byref(user))
    k32.CloseHandle(ctypes.c_void_p(h))
    if not ok:
        return None
    t = pt.Kernel.dwHighDateTime * 2 ** 32 + pt.Kernel.dwLowDateTime
    u = pt.User.dwHighDateTime * 2 ** 32 + pt.User.dwLowDateTime
    return (t + u) / 1e7