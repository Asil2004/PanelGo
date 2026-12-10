"""Ekranni olish va telefondan kelgan sensor/klaviatura kiritishini kompyuterga yetkazish."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import hashlib
import io
import threading
from dataclasses import dataclass

import mss
from PIL import Image

user32 = ctypes.WinDLL("user32", use_last_error=True)

# Koordinatalar haqiqiy piksellarda bo'lishi uchun (125%/150% masshtabda ham)
try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:  # eski Windows
    user32.SetProcessDPIAware()


# ---------------------------------------------------------------- monitorlar
@dataclass
class Monitor:
    index: int          # mss.monitors dagi tartib raqami (1 dan boshlanadi)
    device: str         # \\.\DISPLAY1
    name: str           # adapter nomi, masalan "Virtual Display Driver"
    left: int
    top: int
    width: int
    height: int
    primary: bool
    virtual: bool

    def to_dict(self) -> dict:
        return self.__dict__.copy()


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD), ("szDevice", wt.WCHAR * 32)]


class DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("DeviceName", wt.WCHAR * 32), ("DeviceString", wt.WCHAR * 128),
                ("StateFlags", wt.DWORD), ("DeviceID", wt.WCHAR * 128), ("DeviceKey", wt.WCHAR * 128)]


VIRTUAL_HINTS = ("virtual display", "idd", "parsec", "spacedesk", "mttvdd", "virtual monitor")


def list_monitors() -> list[Monitor]:
    found: list[tuple] = []

    @ctypes.WINFUNCTYPE(ctypes.c_int, wt.HMONITOR, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM)
    def cb(hmon, _hdc, _rect, _data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(info)
        user32.GetMonitorInfoW(hmon, ctypes.byref(info))
        r = info.rcMonitor
        found.append((info.szDevice, r.left, r.top, r.right - r.left, r.bottom - r.top, bool(info.dwFlags & 1)))
        return 1

    user32.EnumDisplayMonitors(None, None, cb, 0)

    with mss.mss() as sct:
        mss_mons = sct.monitors[1:]

    result = []
    for dev, left, top, w, h, primary in found:
        dd = DISPLAY_DEVICEW()
        dd.cb = ctypes.sizeof(dd)
        name = dev
        if user32.EnumDisplayDevicesW(dev, 0, ctypes.byref(dd), 0):
            name = dd.DeviceString or dev  # monitor nomi
        ad = DISPLAY_DEVICEW()
        ad.cb = ctypes.sizeof(ad)
        adapter = ""
        i = 0
        while user32.EnumDisplayDevicesW(None, i, ctypes.byref(ad), 0):
            if ad.DeviceName == dev:
                adapter = ad.DeviceString
                break
            i += 1
        label = adapter or name
        virtual = any(hint in (label + " " + name).lower() for hint in VIRTUAL_HINTS)
        idx = next((n + 1 for n, m in enumerate(mss_mons) if m["left"] == left and m["top"] == top), 0)
        if idx:
            result.append(Monitor(idx, dev, label, left, top, w, h, primary, virtual))
    result.sort(key=lambda m: (not m.primary, m.index))
    return result


def pick_monitor(mode: str, monitors: list[Monitor]) -> Monitor | None:
    if not monitors:
        return None
    if mode == "extend":
        for m in monitors:
            if m.virtual:
                return m
        for m in monitors:
            if not m.primary:
                return m
        return None
    return next((m for m in monitors if m.primary), monitors[0])


# ---------------------------------------------------------------- ekran olish
class Grabber:
    """Monitorni JPEG kadrlarga aylantiradi; o'zgarmagan kadrni qayta yubormaydi."""

    def __init__(self):
        # mss har bir oqim (thread) uchun alohida bo'lishi shart: GDI resurslari oqimga bog'langan
        self._local = threading.local()
        self._last_hash = None

    @property
    def sct(self):
        if not hasattr(self._local, "sct"):
            self._local.sct = mss.mss()
        return self._local.sct

    def grab(self, mon: Monitor, max_width: int, quality: int, force: bool = False) -> bytes | None:
        area = {"left": mon.left, "top": mon.top, "width": mon.width, "height": mon.height}
        shot = self.sct.grab(area)
        digest = hashlib.blake2b(shot.bgra[::97], digest_size=8).digest()  # tez, taxminiy taqqoslash
        if not force and digest == self._last_hash:
            return None
        self._last_hash = digest
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        if img.width > max_width:
            img = img.resize((max_width, round(img.height * max_width / img.width)), Image.BILINEAR)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality, optimize=False)
        return buf.getvalue()

    def reset(self):
        self._last_hash = None


# ---------------------------------------------------------------- kiritish
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000
KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x0002, 0x0004
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTunion(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUTunion)]


def _send(*inputs: INPUT):
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _mouse(flags: int, x: int = 0, y: int = 0, data: int = 0) -> INPUT:
    inp = INPUT(type=INPUT_MOUSE)
    inp.u.mi = MOUSEINPUT(x, y, ctypes.c_ulong(data & 0xFFFFFFFF).value, flags, 0, 0)
    return inp


def _abs(mon: Monitor, fx: float, fy: float) -> tuple[int, int]:
    """Monitor ichidagi 0..1 nuqtani butun virtual ish stoli uchun 0..65535 ga o'tkazadi."""
    vx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    vy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    vh = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    px = mon.left + min(max(fx, 0.0), 1.0) * (mon.width - 1)
    py = mon.top + min(max(fy, 0.0), 1.0) * (mon.height - 1)
    return round((px - vx) * 65535 / max(vw - 1, 1)), round((py - vy) * 65535 / max(vh - 1, 1))


def pointer(mon: Monitor, action: str, fx: float, fy: float, button: str = "left"):
    x, y = _abs(mon, fx, fy)
    base = MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK | MOUSEEVENTF_MOVE
    if action == "move":
        _send(_mouse(base, x, y))
    elif action == "down":
        f = MOUSEEVENTF_RIGHTDOWN if button == "right" else MOUSEEVENTF_LEFTDOWN
        _send(_mouse(base, x, y), _mouse(f))
    elif action == "up":
        f = MOUSEEVENTF_RIGHTUP if button == "right" else MOUSEEVENTF_LEFTUP
        _send(_mouse(base, x, y), _mouse(f))
    elif action == "click":
        down, up = (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP) if button == "right" else (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP)
        _send(_mouse(base, x, y), _mouse(down), _mouse(up))


def scroll(mon: Monitor, fx: float, fy: float, delta: int):
    x, y = _abs(mon, fx, fy)
    _send(_mouse(MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK | MOUSEEVENTF_MOVE, x, y),
          _mouse(MOUSEEVENTF_WHEEL, data=delta))


VK = {"enter": 0x0D, "backspace": 0x08, "tab": 0x09, "esc": 0x1B, "left": 0x25, "up": 0x26,
      "right": 0x27, "down": 0x28, "delete": 0x2E, "home": 0x24, "end": 0x23,
      "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B,
      "volup": 0xAF, "voldown": 0xAE, "mute": 0xAD, "playpause": 0xB3, "d": 0x44}


def _key(vk: int = 0, scan: int = 0, flags: int = 0) -> INPUT:
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    return inp


def type_text(text: str):
    seq = []
    for ch in text:
        if ch == "\n":
            seq += [_key(VK["enter"]), _key(VK["enter"], flags=KEYEVENTF_KEYUP)]
            continue
        data = ch.encode("utf-16-le")
        for i in range(0, len(data), 2):
            code = int.from_bytes(data[i:i + 2], "little")
            seq +=[_key(0, code, KEYEVENTF_UNICODE), _key(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)]
    if seq:
        _send(*seq)


def press(combo: str):
    """'enter', 'ctrl+c', 'alt+tab' kabi tugmalar."""
    keys = []
    for part in combo.lower().split("+"):
        if part in VK:
            keys.append(VK[part])
        elif len(part) == 1:
            keys.append(ord(part.upper()))
    if not keys:
        return
    _send(*[_key(k) for k in keys], *[_key(k, flags=KEYEVENTF_KEYUP) for k in reversed(keys)])
