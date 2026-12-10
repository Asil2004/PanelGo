"""Qo'shimcha sahifalar uchun ma'lumotlar: GPU, jarayonlar, AI sessiyalari, AI limitlari, GitHub, tezkor tugmalar."""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import time
from pathlib import Path

import psutil

log = logging.getLogger("panelgo.extras")
NO_WINDOW = 0x08000000  # konsol oynasi chaqnab ketmasin


def _run(args: list[str], timeout: float = 10) -> str | None:
    try:
        r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=timeout,
                           creationflags=NO_WINDOW)
        return r.stdout if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


# ---------------------------------------------------------------- GPU (NVIDIA)
NVSMI = shutil.which("nvidia-smi")


def gpu() -> dict | None:
    if not NVSMI:
        return None
    out = _run([NVSMI, "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
                "--format=csv,noheader,nounits"], timeout=5)
    if not out:
        return None
    try:
        name, util, temp, used, total = [p.strip() for p in out.splitlines()[0].split(",")]
        return {"name": name.replace("NVIDIA ", "").replace("GeForce ", ""), "util": int(float(util)),
                "temp": int(float(temp)), "vram_used": round(float(used) / 1024, 1),
                "vram_total": round(float(total) / 1024, 1)}
    except ValueError:
        return None


def disks() -> list[dict]:
    out = []
    for p in psutil.disk_partitions(all=False):
        if "cdrom" in p.opts or not p.fstype:
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
        except OSError:
            continue
        out.append({"name": p.device.rstrip("\\"), "used": round(u.used / 2**30), "total": round(u.total / 2**30),
                    "pct": round(u.percent)})
    return out


# ---------------------------------------------------------------- jarayonlar
class Procs:
    def __init__(self):
        self.ncpu = psutil.cpu_count() or 1

    def top(self, n: int = 12) -> list[dict]:
        rows: dict[str, dict] = {}
        for p in psutil.process_iter(["name", "memory_info"]):
            try:
                cpu = p.cpu_percent(None) / self.ncpu
                name = (p.info["name"] or "?").removesuffix(".exe")
                mem = p.info["memory_info"].rss if p.info["memory_info"] else 0
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            if name in ("System Idle Process", "Idle"):
                continue
            r = rows.setdefault(name, {"name": name, "cpu": 0.0, "mem": 0, "count": 0})
            r["cpu"] += cpu
            r["mem"] += mem
            r["count"] += 1
        items = sorted(rows.values(), key=lambda r: (r["cpu"], r["mem"]), reverse=True)[:n]
        for r in items:
            r["cpu"] = round(r["cpu"], 1)
            r["mem"] = round(r["mem"] / 2**20)
        return items


# ---------------------------------------------------------------- AI sessiyalari (Claude Code)
CLAUDE_PROJECTS = Path.home() / ".claude" / "projects"


def _tail_info(path: Path) -> tuple[str | None, str | None]:
    """jsonl faylning oxiridan ish papkasi va oxirgi yozuv turini oladi."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 65536))
            lines = f.read().decode("utf-8", "replace").splitlines()[1:]
    except OSError:
        return None, None
    cwd = last = None
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if last is None and d.get("type") in ("user", "assistant"):
            last = d["type"]
        if cwd is None and d.get("cwd"):
            cwd = d["cwd"]
        if cwd and last:
            break
    return cwd, last


def sessions(limit: int = 8) -> list[dict]:
    if not CLAUDE_PROJECTS.exists():
        return []
    now = time.time()
    files = []
    for f in CLAUDE_PROJECTS.glob("*/*.jsonl"):
        try:
            m = f.stat().st_mtime
        except OSError:
            continue
        if now - m < 24 * 3600:
            files.append((m, f))
    out = []
    for mtime, f in sorted(files, reverse=True)[:limit]:
        cwd, last = _tail_info(f)
        name = Path(cwd).name if cwd else f.parent.name
        if "scratch-workspaces" in (cwd or f.parent.name):
            name = "Papkasiz sessiya"
        age = now - mtime
        status = "working" if age < 25 else ("waiting" if age < 30 * 60 and last == "assistant" else "idle")
        out.append({"app": "Claude Code", "name": name, "status": status, "age": round(age)})
    return out


# ---------------------------------------------------------------- AI limitlari
async def quotas(http, url: str) -> list[dict] | None:
    """Claude va Antigravity limitlari kompyuterdagi PhoneBox agentidan olinadi (u shu ma'lumotni o'qiy oladi)."""
    try:
        async with http.get(url, timeout=8) as r:
            d = await r.json()
    except Exception as exc:
        log.debug("quotas: %s", exc)
        return None
    out = []
    for p in d.get("providers", []):
        if not p.get("limits"):
            continue
        out.append({"name": p.get("name"), "plan": p.get("plan"),
                    "limits": [{"label": l["label"], "pct": round(l.get("percent") or 0),
                                "resets": (l.get("resetsAt") or 0) / 1000 or None,
                                "level": l.get("severity", "normal")} for l in p["limits"]]})
    return out


# ---------------------------------------------------------------- GitHub (gh CLI orqali)
GH = shutil.which("gh") or os.path.expandvars(r"%ProgramFiles%\GitHub CLI\gh.exe")


def github(user: str | None) -> dict | None:
    if not GH or not os.path.exists(GH):
        return None
    me = user or (_run([GH, "api", "user", "--jq", ".login"]) or "").strip()
    if not me:
        return None
    notes_raw = _run([GH, "api", "notifications?per_page=20"]) or "[]"
    repos_raw = _run([GH, "api", f"users/{me}/repos?per_page=100&sort=pushed"]) or "[]"
    prs_raw = _run([GH, "api", f"search/issues?q=is:open+is:pr+involves:{me}&per_page=10"]) or "{}"
    try:
        notes = json.loads(notes_raw)
        repos = json.loads(repos_raw)
        prs = json.loads(prs_raw).get("items", [])
    except json.JSONDecodeError:
        return None
    return {
        "user": me,
        "notifications": [{"repo": n["repository"]["name"], "title": n["subject"]["title"],
                           "type": n["subject"]["type"], "reason": n["reason"]} for n in notes[:12]],
        "repos": sorted([{"name": r["name"], "stars": r["stargazers_count"], "forks": r["forks_count"],
                          "issues": r["open_issues_count"], "pushed": r["pushed_at"]} for r in repos if not r.get("fork")],
                        key=lambda r: (-r["stars"], r["name"]))[:10],
        "prs": [{"title": p["title"], "repo": p["repository_url"].rsplit("/", 1)[-1], "number": p["number"]} for p in prs],
    }


# ---------------------------------------------------------------- tezkor tugmalar
# Telefon faqat id yuboradi; nima ishga tushishi shu yerda (yoki config.json'da) belgilanadi.
DEFAULT_SHORTCUTS = [
    {"id": "explorer", "label": "Fayllar", "icon": "📁", "run": ["explorer.exe"]},
    {"id": "youtube", "label": "YouTube", "icon": "▶️", "run": ["cmd", "/c", "start", "", "https://www.youtube.com"]},
    {"id": "terminal", "label": "Terminal", "icon": "⌨️", "run": ["wt.exe"]},
    {"id": "taskmgr", "label": "Vazifalar", "icon": "📊", "run": ["taskmgr.exe"]},
    {"id": "settings", "label": "Sozlamalar", "icon": "⚙️", "run": ["cmd", "/c", "start", "", "ms-settings:"]},
    {"id": "calc", "label": "Kalkulyator", "icon": "🧮", "run": ["calc.exe"]},
    {"id": "snip", "label": "Skrinshot", "icon": "✂️", "run": ["cmd", "/c", "start", "", "ms-screenclip:"]},
    {"id": "desktop", "label": "Ish stoli", "icon": "🖥️", "keys": "win+d"},
    {"id": "mute", "label": "Ovozsiz", "icon": "🔇", "keys": "mute"},
    {"id": "playpause", "label": "Ijro/Pauza", "icon": "⏯️", "keys": "playpause"},
    {"id": "lock", "label": "Qulflash", "icon": "🔒", "run": ["rundll32.exe", "user32.dll,LockWorkStation"], "confirm": True},
    {"id": "sleep", "label": "Uyqu", "icon": "🌙", "run": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], "confirm": True},
]


def public_shortcuts(items: list[dict]) -> list[dict]:
    return [{k: s[k] for k in ("id", "label", "icon", "confirm") if k in s} for s in items]


def run_shortcut(items: list[dict], sid: str) -> bool:
    from . import screen
    s = next((x for x in items if x["id"] == sid), None)
    if s is None:
        return False
    if "keys" in s:
        screen.press(s["keys"])
        return True
    try:
        subprocess.Popen(s["run"], creationflags=NO_WINDOW, close_fds=True)
        return True
    except OSError as exc:
        log.warning("tugma %s: %s", sid, exc)
        return False
