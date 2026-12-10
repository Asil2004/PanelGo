"""AI limitlari: Claude (Claude Code akkaunti) va Antigravity, faqat shu kompyuterdagi manbalardan.

Claude
    Claude Code o'z kirish kalitini ~/.claude/.credentials.json faylida saqlaydi. PanelGo bu faylni faqat
    o'qiydi va shu kalit bilan Anthropic'ning foydalanish (usage) manzilidan limitlarni so'raydi.
    Kalitni hech qachon yangilamaydi (refresh): buni Claude Code o'zi qiladi, aks holda Claude Code'dagi
    kirish buzilishi mumkin. Kalit jurnalga yozilmaydi va telefonga yuborilmaydi.
    Bu manzil hujjatlashtirilmagan, shuning uchun so'rovlar kamida 5 daqiqa oralig'ida yuboriladi.

Antigravity
    Antigravity'ning ichki serveri (language_server) ~/.gemini/antigravity/daemon/hub_*.json faylida
    o'z portini va ichki tekshiruv kalitini e'lon qiladi. PanelGo shu serverdan (127.0.0.1) limitlarni so'raydi.
    Ma'lumot kompyuterdan tashqariga chiqmaydi. Antigravity yopiq bo'lsa, oxirgi ma'lum qiymat ko'rsatiladi.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime
from pathlib import Path

import psutil

log = logging.getLogger("panelgo.quotas")

HOME = Path.home()
CLAUDE_CREDS = HOME / ".claude" / ".credentials.json"
CLAUDE_USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
AG_DAEMON = HOME / ".gemini" / "antigravity" / "daemon"
AG_RPC = "/exa.language_server_pb.LanguageServerService/"

CLAUDE_EVERY = 300      # soniya: Anthropic'ga so'rovlar oralig'i
AG_EVERY = 60
AG_PLAN_EVERY = 1800    # GetUserStatus katta javob qaytaradi, tarif kamdan-kam o'zgaradi

PLANS = {"pro": "Pro", "max": "Max", "team": "Team", "enterprise": "Enterprise", "free": "Free"}


def _ts(value) -> float | None:
    """ISO vaqt yoki millisoniya/soniya -> unix soniya."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return value / 1000 if value > 1e11 else float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _level(pct: float) -> str:
    return "critical" if pct >= 95 else "warning" if pct >= 80 else "normal"


def _limit(label: str, pct, resets) -> dict:
    pct = max(0, min(100, round(float(pct or 0))))
    return {"label": label, "pct": pct, "resets": _ts(resets), "level": _level(pct)}


# ---------------------------------------------------------------- Claude
def parse_claude(d: dict) -> list[dict]:
    out = []
    for l in d.get("limits") or []:
        kind = l.get("kind")
        model = ((l.get("scope") or {}).get("model") or {}).get("display_name")
        label = {"session": "5 soatlik", "weekly_all": "Haftalik"}.get(kind) or (
            f"Haftalik · {model or 'model'}" if kind == "weekly_scoped" else (kind or "Limit"))
        out.append(_limit(label, l.get("percent"), l.get("resets_at")))
    if not out:  # eski ko'rinish: five_hour / seven_day / seven_day_opus ...
        names = {"five_hour": "5 soatlik", "seven_day": "Haftalik", "seven_day_opus": "Haftalik · Opus",
                 "seven_day_sonnet": "Haftalik · Sonnet"}
        for key, label in names.items():
            o = d.get(key)
            if isinstance(o, dict) and o.get("utilization") is not None:
                out.append(_limit(label, o.get("utilization"), o.get("resets_at")))
    return out


def _claude_login() -> tuple[str | None, float, str | None]:
    """(kalit, muddati soniyada, tarif). Fayl yo'q yoki buzuq bo'lsa kalit None."""
    try:
        o = json.loads(CLAUDE_CREDS.read_text(encoding="utf-8")).get("claudeAiOauth") or {}
    except (OSError, ValueError):
        return None, 0, None
    plan = o.get("subscriptionType")
    return o.get("accessToken") or None, (o.get("expiresAt") or 0) / 1000, PLANS.get(str(plan).lower(), plan)


# ---------------------------------------------------------------- Antigravity
def _ag_hub() -> dict | None:
    """Ishlab turgan Antigravity serverining port va kalitini topadi (eng yangi fayldan boshlab)."""
    try:
        files = sorted(AG_DAEMON.glob("hub_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return None
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            proc = psutil.Process(int(d["pid"]))
            # PID boshqa dasturga o'tgan bo'lishi mumkin: faqat Antigravity serveriga ishonamiz
            if proc.name().lower().startswith("language_server") and d.get("httpPort") and d.get("csrfToken"):
                return d
        except (OSError, ValueError, KeyError, psutil.Error):
            continue
    return None


def parse_antigravity(d: dict) -> list[dict]:
    resp = d.get("response") if isinstance(d.get("response"), dict) else d
    groups = resp.get("groups") or []
    out = []
    for g in groups:
        gname = g.get("displayName") or g.get("name") or ""
        low = gname.lower()
        prefix = "Gemini" if "gemini" in low else "Claude/GPT" if ("claude" in low or "gpt" in low) else gname
        for b in g.get("buckets") or []:
            bid = (b.get("bucketId") or b.get("id") or "").lower()
            window = b.get("window") or ""
            if window == "5h" or "5h" in bid:
                label, order = "5 soatlik", 0
            elif window == "weekly" or "weekly" in bid:
                label, order = "Haftalik", 1
            else:
                label, order = b.get("displayName") or bid, 2
            if len(groups) > 1:
                label = f"{label} ({prefix})"
            rem = (b.get("remaining") or {}).get("remainingFraction", b.get("remainingFraction"))
            if not isinstance(rem, (int, float)) or not 0 <= rem <= 1:
                continue  # noma'lum qiymatni "ishlatilmagan" deb ko'rsatmaymiz
            item = _limit(label, (1 - rem) * 100, b.get("resetTime"))
            item["_o"] = (1 if prefix == "Claude/GPT" else 0, order)
            out.append(item)
    out.sort(key=lambda x: x.pop("_o"))
    return out


def parse_ag_plan(d: dict) -> str | None:
    u = d.get("userStatus") or d
    name = (((u.get("planStatus") or {}).get("planInfo")) or {}).get("planName")
    return name or (u.get("userTier") or {}).get("name")


# ---------------------------------------------------------------- umumiy
class Quotas:
    def __init__(self):
        self.claude: dict | None = None
        self.ag: dict | None = None
        self._claude_due = 0.0
        self._ag_due = 0.0
        self._ag_plan: str | None = None
        self._ag_plan_due = 0.0

    async def read(self, http) -> list[dict] | None:
        now = time.time()
        if now >= self._claude_due:
            await self._read_claude(http, now)
        if now >= self._ag_due:
            self._ag_due = now + AG_EVERY
            await self._read_ag(http, now)
        out = [p for p in (self.claude, self.ag) if p]
        return out or None

    def _keep(self, cur: dict | None, name: str, plan, error: str) -> dict:
        """Oxirgi ma'lum limitlarni xato izohi bilan saqlaydi."""
        base = dict(cur) if cur else {"name": name, "plan": plan, "limits": []}
        base["error"] = error
        return base

    async def _read_claude(self, http, now: float):
        self._claude_due = now + CLAUDE_EVERY
        token, expires, plan = _claude_login()
        if not token:
            self.claude = None if not CLAUDE_CREDS.exists() else self._keep(
                self.claude, "Claude", plan, "Claude Code'ga kirilmagan")
            return
        if expires and expires < now:
            self.claude = self._keep(self.claude, "Claude", plan, "Kirish kaliti eskirgan, Claude Code ishga tushganda yangilanadi")
            self._claude_due = now + 60  # Claude Code yangilashi bilan tezroq qaytamiz
            return
        headers = {"Authorization": f"Bearer {token}", "anthropic-beta": "oauth-2025-04-20"}
        try:
            async with http.get(CLAUDE_USAGE_URL, headers=headers, timeout=15) as r:
                if r.status in (429, 503):
                    wait = r.headers.get("Retry-After", "")
                    self._claude_due = now + max(CLAUDE_EVERY, int(wait) if wait.isdigit() else 600)
                    self.claude = self._keep(self.claude, "Claude", plan, "Anthropic so'rovlarni vaqtincha chekladi")
                    return
                if r.status == 401:
                    self.claude = self._keep(self.claude, "Claude", plan, "Kirish kaliti qabul qilinmadi, Claude Code ishga tushganda yangilanadi")
                    return
                if r.status != 200:
                    self.claude = self._keep(self.claude, "Claude", plan, f"Limitlarni olib bo'lmadi (HTTP {r.status})")
                    return
                data = await r.json(content_type=None)
        except Exception as exc:  # tarmoq yo'q va h.k.; kalit hech qachon jurnalga tushmaydi
            log.info("Claude limitlari: %s", type(exc).__name__)
            self.claude = self._keep(self.claude, "Claude", plan, "Internetga ulanib bo'lmadi")
            self._claude_due = now + 120
            return
        limits = parse_claude(data if isinstance(data, dict) else {})
        self.claude = {"name": "Claude", "plan": plan, "limits": limits,
                       "error": None if limits else "Javobda limitlar yo'q"}

    async def _read_ag(self, http, now: float):
        hub = _ag_hub()
        if not hub:
            if self.ag:
                self.ag = self._keep(self.ag, "Antigravity", self.ag.get("plan"), "Antigravity yopiq, oxirgi ma'lum qiymat")
            return
        base = f"http://127.0.0.1:{int(hub['httpPort'])}{AG_RPC}"
        headers = {"Content-Type": "application/json", "Connect-Protocol-Version": "1",
                   "X-Codeium-Csrf-Token": str(hub["csrfToken"])}

        async def rpc(method: str):
            async with http.post(base + method, data=b"{}", headers=headers, timeout=6) as r:
                return await r.json(content_type=None) if r.status == 200 else None

        try:
            summary = await rpc("RetrieveUserQuotaSummary")
            if now >= self._ag_plan_due:
                self._ag_plan_due = now + AG_PLAN_EVERY
                status = await rpc("GetUserStatus")
                self._ag_plan = (parse_ag_plan(status) if isinstance(status, dict) else None) or self._ag_plan
        except Exception as exc:
            log.info("Antigravity limitlari: %s", type(exc).__name__)
            summary = None
        limits = parse_antigravity(summary) if isinstance(summary, dict) else []
        if limits:
            self.ag = {"name": "Antigravity", "plan": self._ag_plan or "Antigravity", "limits": limits, "error": None}
        else:
            self.ag = self._keep(self.ag, "Antigravity", self._ag_plan, "Antigravity limitlarini o'qib bo'lmadi")
