"""Virtual monitorning o'lchamini telefonga moslash (ChangeDisplaySettingsEx)."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt

user32 = ctypes.WinDLL("user32")

ENUM_CURRENT_SETTINGS = -1
DM_PELSWIDTH, DM_PELSHEIGHT, DM_DISPLAYFREQUENCY = 0x80000, 0x100000, 0x400000
CDS_UPDATEREGISTRY = 0x01


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wt.WCHAR * 32), ("dmSpecVersion", wt.WORD), ("dmDriverVersion", wt.WORD),
        ("dmSize", wt.WORD), ("dmDriverExtra", wt.WORD), ("dmFields", wt.DWORD),
        ("dmPositionX", wt.LONG), ("dmPositionY", wt.LONG), ("dmDisplayOrientation", wt.DWORD),
        ("dmDisplayFixedOutput", wt.DWORD), ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short), ("dmCollate", ctypes.c_short),
        ("dmFormName", wt.WCHAR * 32), ("dmLogPixels", wt.WORD), ("dmBitsPerPel", wt.DWORD),
        ("dmPelsWidth", wt.DWORD), ("dmPelsHeight", wt.DWORD), ("dmDisplayFlags", wt.DWORD),
        ("dmDisplayFrequency", wt.DWORD), ("dmICMMethod", wt.DWORD), ("dmICMIntent", wt.DWORD),
        ("dmMediaType", wt.DWORD), ("dmDitherType", wt.DWORD), ("dmReserved1", wt.DWORD),
        ("dmReserved2", wt.DWORD), ("dmPanningWidth", wt.DWORD), ("dmPanningHeight", wt.DWORD),
    ]


def modes(device: str) -> list[tuple[int, int, int]]:
    out, i = set(), 0
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(dm)
    while user32.EnumDisplaySettingsW(device, i, ctypes.byref(dm)):
        out.add((dm.dmPelsWidth, dm.dmPelsHeight, dm.dmDisplayFrequency))
        i += 1
    return sorted(out)


def best_mode(device: str, phone_w: int, phone_h: int, max_w: int = 1600) -> tuple[int, int] | None:
    """Telefon nisbatiga eng yaqin, max_w dan katta bo'lmagan eng katta o'lcham."""
    if phone_h > phone_w:
        phone_w, phone_h = phone_h, phone_w
    ratio = phone_w / phone_h
    cands = {(w, h) for w, h, _ in modes(device) if w <= max_w and w >= h}
    if not cands:
        return None
    return min(cands, key=lambda m: (round(abs(m[0] / m[1] - ratio), 2), -m[0]))


def set_mode(device: str, width: int, height: int) -> bool:
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(dm)
    if not user32.EnumDisplaySettingsW(device, ENUM_CURRENT_SETTINGS, ctypes.byref(dm)):
        return False
    if (dm.dmPelsWidth, dm.dmPelsHeight) == (width, height):
        return True
    dm.dmPelsWidth, dm.dmPelsHeight = width, height
    dm.dmFields = DM_PELSWIDTH | DM_PELSHEIGHT
    return user32.ChangeDisplaySettingsExW(device, ctypes.byref(dm), None, CDS_UPDATEREGISTRY, None) == 0
