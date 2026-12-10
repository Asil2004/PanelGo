"""Windows bildirishnomalarini o'qish.

Windows har bir toast bildirishnomani foydalanuvchining bildirishnomalar bazasida
(wpndatabase.db, SQLite) saqlaydi. Bu modul bazani faqat o'qish rejimida ochib,
yangi qatorlarni kuzatadi. Bu Windows'ning rasmiy API'si emas: kelajakdagi
yangilanishda baza tuzilishi o'zgarsa, shu fayl tuzatiladi.
"""
from __future__ import annotations

import logging
import os
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict

log = logging.getLogger("panelgo.notifications")

DB_PATH = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Notifications\wpndatabase.db")

# Windows FILETIME (1601-yildan 100 ns birliklarda) -> Unix vaqti
_FILETIME_EPOCH = 116444736000000000

# Ilova identifikatoridan chiroyli nom olish uchun ma'lum nomlar
KNOWN_APPS = {
    "telegram": "Telegram",
    "antigravity": "Antigravity",
    "claude": "Claude",
    "screensketch": "Snipping Tool",
    "outlook": "Outlook",
    "teams": "Teams",
    "discord": "Discord",
    "chrome": "Chrome",
    "msedge": "Edge",
    "yandex": "Yandex",
    "whatsapp": "WhatsApp",
    "windows.systemtoast": "Windows",
    "securityandmaintenance": "Windows Security",
    "defender": "Windows Security",
}


@dataclass
class Notification:
    id: int
    app: str
    app_id: str
    title: str
    text: str
    time: float

    def to_dict(self) -> dict:
        return asdict(self)


def app_name(primary_id: str) -> str:
    low = primary_id.lower()
    for key, name in KNOWN_APPS.items():
        if key in low:
            return name
    # "Publisher.AppName_hash!App" yoki "electron.app.Name" -> "AppName"
    base = primary_id.split("!")[0]
    base = base.split("_")[0]
    base = base.split("\\")[-1]
    base = re.sub(r"\.exe$", "", base, flags=re.I)
    part = base.split(".")[-1] if "." in base else base
    return (part[:1].upper() + part[1:]) if part else primary_id


def parse_payload(payload: bytes | str) -> tuple[str, str]:
    """Toast XML'idan sarlavha va matnni ajratib oladi."""
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8", errors="replace")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return "", re.sub(r"<[^>]+>", " ", payload).strip()[:300]
    texts = [t.text.strip() for t in root.iter("text") if t.text and t.text.strip()]
    if not texts:
        return "", ""
    title = texts[0]
    body = "\n".join(texts[1:])
    return title, body


class NotificationWatcher:
    def __init__(self, ignore_apps: list[str] | None = None):
        self.ignore = [a.lower() for a in (ignore_apps or [])]
        self.last_order = self._max_order()

    def _connect(self) -> sqlite3.Connection:
        # mode=ro: Windows'ning o'z yozishlariga xalaqit bermaymiz
        return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=2)

    def _max_order(self) -> int:
        try:
            c = self._connect()
            try:
                return c.execute("select coalesce(max([Order]), 0) from Notification").fetchone()[0]
            finally:
                c.close()
        except sqlite3.Error as exc:
            log.warning("bildirishnomalar bazasini o'qib bo'lmadi: %s", exc)
            return 0

    def recent(self, limit: int = 30) -> list[Notification]:
        """Hozir Harakatlar markazida turgan oxirgi bildirishnomalar."""
        return self._query("n.[Order] > 0", (), limit, newest_first=True)

    def poll(self) -> list[Notification]:
        """Oxirgi tekshiruvdan keyin kelgan yangi bildirishnomalar."""
        items = self._query("n.[Order] > ?", (self.last_order,), 50, newest_first=False)
        return items

    def _query(self, where: str, args: tuple, limit: int, newest_first: bool) -> list[Notification]:
        order = "desc" if newest_first else "asc"
        sql = (
            "select n.[Order], n.Id, n.Payload, n.ArrivalTime, h.PrimaryId "
            "from Notification n join NotificationHandler h on h.RecordId = n.HandlerId "
            f"where n.Type = 'toast' and {where} order by n.[Order] {order} limit {int(limit)}"
        )
        try:
            c = self._connect()
            try:
                rows = c.execute(sql, args).fetchall()
            finally:
                c.close()  # "with" ulanishni yopmaydi, ochiq qolsa Windows bazasi bilan to'qnashadi
        except sqlite3.Error as exc:
            log.warning("bildirishnomalar bazasini o'qib bo'lmadi: %s", exc)
            return []
        out = []
        for order_no, nid, payload, arrival, primary in rows:
            if not newest_first:
                self.last_order = max(self.last_order, order_no)
            name = app_name(primary or "")
            if any(i in name.lower() or i in (primary or "").lower() for i in self.ignore):
                continue
            title, text = parse_payload(payload or b"")
            if not title and not text:
                continue
            ts = (arrival - _FILETIME_EPOCH) / 1e7 if arrival else time.time()
            out.append(Notification(nid, name, primary or "", title, text, ts))
        return out
