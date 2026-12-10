"""Bosh sahifa uchun ma'lumotlar: tizim yuklamasi, musiqa (Windows media boshqaruvi) va ob-havo."""
from __future__ import annotations

import base64
import logging
import platform
import time

import psutil

log = logging.getLogger("panelgo.system")


# ---------------------------------------------------------------- tizim
def cpu_name() -> str:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except OSError:
        return platform.processor()


class Stats:
    def __init__(self):
        self.cpu = cpu_name()
        self._net = psutil.net_io_counters()
        self._t = time.monotonic()
        psutil.cpu_percent(None)

    def read(self) -> dict:
        now = time.monotonic()
        net = psutil.net_io_counters()
        dt = max(now - self._t, 0.001)
        down = (net.bytes_recv - self._net.bytes_recv) / dt
        up = (net.bytes_sent - self._net.bytes_sent) / dt
        self._net, self._t = net, now
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("C:\\")
        bat = psutil.sensors_battery()
        return {
            "cpu": round(psutil.cpu_percent(None)),
            "cpu_name": self.cpu,
            "cpu_freq": round((psutil.cpu_freq().current or 0) / 1000, 1) if psutil.cpu_freq() else None,
            "ram": round(mem.percent),
            "ram_used": round(mem.used / 2**30, 1),
            "ram_total": round(mem.total / 2**30),
            "disk": round(disk.percent),
            "disk_free": round(disk.free / 2**30),
            "down": round(down),
            "up": round(up),
            "battery": round(bat.percent) if bat else None,
            "charging": bat.power_plugged if bat else None,
        }


# ---------------------------------------------------------------- musiqa
try:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as SessionManager,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
    )
    from winrt.windows.storage.streams import Buffer, InputStreamOptions
except ImportError:  # winrt o'rnatilmagan bo'lsa musiqa kartochkasi bo'sh turadi
    SessionManager = None

APP_NAMES = {"browser": "Yandex", "chrome": "Chrome", "msedge": "Edge", "spotify": "Spotify",
             "firefox": "Firefox", "telegram": "Telegram", "vlc": "VLC", "zunemusic": "Media Player"}


def _app_label(app_id: str) -> str:
    low = app_id.lower()
    for key, name in APP_NAMES.items():
        if key in low:
            return name
    return app_id.split("!")[0].split("\\")[-1].removesuffix(".exe").split(".")[-1] or app_id


class Media:
    def __init__(self):
        self._mgr = None
        self._thumb_key = None
        self._thumb = None

    async def _session(self):
        if SessionManager is None:
            return None
        if self._mgr is None:
            self._mgr = await SessionManager.request_async()
        return self._mgr.get_current_session()

    async def read(self) -> dict | None:
        try:
            s = await self._session()
            if s is None:
                return None
            props = await s.try_get_media_properties_async()
            info = s.get_playback_info()
            tl = s.get_timeline_properties()
            key = (props.title, props.artist)
            if key != self._thumb_key:
                self._thumb_key, self._thumb = key, await self._read_thumb(props.thumbnail)
            pos = tl.position.total_seconds() if tl.position else 0
            dur = tl.end_time.total_seconds() if tl.end_time else 0
            playing = info.playback_status == PlaybackStatus.PLAYING
            if playing and tl.last_updated_time:  # Windows pozitsiyani kam yangilaydi, o'zimiz hisoblaymiz
                pos += max(0.0, time.time() - tl.last_updated_time.timestamp())
            return {
                "title": props.title, "artist": props.artist, "album": props.album_title,
                "app": _app_label(s.source_app_user_model_id or ""),
                "playing": playing, "position": min(pos, dur) if dur else pos, "duration": dur,
                "thumb": self._thumb,
            }
        except Exception as exc:
            log.debug("media: %s", exc)
            self._mgr = None
            return None

    async def _read_thumb(self, ref) -> str | None:
        if ref is None:
            return None
        try:
            stream = await ref.open_read_async()
            size = int(stream.size)
            if not size or size > 2_000_000:
                return None
            buf = Buffer(size)
            await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
            mime = stream.content_type or "image/jpeg"
            return f"data:{mime};base64," + base64.b64encode(bytes(buf)).decode()
        except Exception as exc:
            log.debug("media thumb: %s", exc)
            return None

    async def control(self, action: str) -> bool:
        s = await self._session()
        if s is None:
            return False
        fn = {"toggle": s.try_toggle_play_pause_async, "next": s.try_skip_next_async,
              "prev": s.try_skip_previous_async}.get(action)
        return bool(fn and await fn())


# ---------------------------------------------------------------- ob-havo
WMO = {0: ("Ochiq", "sun"), 1: ("Asosan ochiq", "sun"), 2: ("Qisman bulutli", "cloud-sun"), 3: ("Bulutli", "cloud"),
       45: ("Tuman", "fog"), 48: ("Tuman", "fog"), 51: ("Mayda yomg'ir", "rain"), 53: ("Mayda yomg'ir", "rain"),
       55: ("Mayda yomg'ir", "rain"), 61: ("Yomg'ir", "rain"), 63: ("Yomg'ir", "rain"), 65: ("Kuchli yomg'ir", "rain"),
       71: ("Qor", "snow"), 73: ("Qor", "snow"), 75: ("Kuchli qor", "snow"), 77: ("Qor", "snow"),
       80: ("Jala", "rain"), 81: ("Jala", "rain"), 82: ("Kuchli jala", "rain"), 85: ("Qor", "snow"), 86: ("Qor", "snow"),
       95: ("Momaqaldiroq", "storm"), 96: ("Momaqaldiroq", "storm"), 99: ("Momaqaldiroq", "storm")}


async def weather(session, lat: float, lon: float) -> dict | None:
    url = ("https://api.open-meteo.com/v1/forecast"
           f"?latitude={lat}&longitude={lon}&timezone=auto&forecast_days=7"
           "&current=temperature_2m,apparent_temperature,weather_code,is_day,relative_humidity_2m,wind_speed_10m"
           "&hourly=temperature_2m,weather_code,precipitation_probability,is_day"
           "&daily=temperature_2m_max,temperature_2m_min,weather_code,precipitation_probability_max,sunrise,sunset")
    try:
        async with session.get(url, timeout=15) as r:
            d = await r.json()
        cur, day, hr = d["current"], d["daily"], d["hourly"]
        text, icon = WMO.get(cur["weather_code"], ("", "cloud"))
        if icon == "sun" and not cur.get("is_day", 1):
            icon = "moon"
        # joriy soatdan boshlab 12 soat
        start = next((i for i, t in enumerate(hr["time"]) if t[:13] >= cur["time"][:13]), 0)
        hourly = []
        for i in range(start, min(start + 12, len(hr["time"]))):
            ic = WMO.get(hr["weather_code"][i], ("", "cloud"))[1]
            if ic == "sun" and not hr["is_day"][i]:
                ic = "moon"
            hourly.append({"time": hr["time"][i][11:16], "temp": round(hr["temperature_2m"][i]), "icon": ic,
                           "rain": hr["precipitation_probability"][i]})
        daily = [{"date": day["time"][i], "max": round(day["temperature_2m_max"][i]),
                  "min": round(day["temperature_2m_min"][i]), "icon": WMO.get(day["weather_code"][i], ("", "cloud"))[1],
                  "text": WMO.get(day["weather_code"][i], ("", ""))[0], "rain": day["precipitation_probability_max"][i]}
                 for i in range(len(day["time"]))]
        return {"temp": round(cur["temperature_2m"]), "feels": round(cur["apparent_temperature"]),
                "max": round(day["temperature_2m_max"][0]), "min": round(day["temperature_2m_min"][0]),
                "humidity": cur.get("relative_humidity_2m"), "wind": round(cur.get("wind_speed_10m") or 0),
                "sunrise": day["sunrise"][0][11:16], "sunset": day["sunset"][0][11:16],
                "text": text, "icon": icon, "hourly": hourly, "daily": daily}
    except Exception as exc:
        log.warning("ob-havo: %s", exc)
        return None
