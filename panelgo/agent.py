"""PanelGo agenti: telefon uchun veb-ilovani beradi, bildirishnomalar va ekranni uzatadi.

Ishga tushirish:  py -3 -m panelgo.agent
"""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

from aiohttp import WSMsgType, web

from . import display_mode, extras, screen, system
from .notifications import NotificationWatcher

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
CONFIG_PATH = ROOT.parent / "config.json"

DEFAULT_CONFIG = {
    "port": 8800,
    "token": "",
    "ignore_apps": ["Snipping Tool"],
    "notify_poll_seconds": 1.5,
    "screen": {"fps": 12, "max_width": 1280, "quality": 60},
    "weather": {"lat": 40.097, "lon": 65.386, "name": "Navoiy"},
    # Claude/Antigravity limitlari shu kompyuterdagi PhoneBox agentidan olinadi
    "quotas_url": "http://127.0.0.1:8765/api/quotas",
    "github_user": "",
    "worldclocks": [["Toshkent", "Asia/Tashkent"], ["Moskva", "Europe/Moscow"], ["Istanbul", "Europe/Istanbul"],
                    ["London", "Europe/London"], ["Nyu-York", "America/New_York"], ["Tokio", "Asia/Tokyo"]],
}

log = logging.getLogger("panelgo")


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if CONFIG_PATH.exists():
        user = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    if not cfg["token"]:
        cfg["token"] = secrets.token_urlsafe(16)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    return cfg


def lan_addresses() -> list[str]:
    addrs = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127."):
                addrs.add(ip)
    except OSError:
        pass
    return sorted(addrs)


# ---------------------------------------------------------------- holat
class Hub:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.clients: set[web.WebSocketResponse] = set()
        self.watcher = NotificationWatcher(cfg.get("ignore_apps"))
        self.history = [n.to_dict() for n in reversed(self.watcher.recent(30))]
        self.stats = system.Stats()
        self.media = system.Media()
        self.procs = extras.Procs()
        self.shortcuts = cfg.get("shortcuts") or extras.DEFAULT_SHORTCUTS
        self.thumb = None
        self.state = {"host": socket.gethostname(), "stats": None, "media": None, "weather": None,
                      "place": cfg["weather"].get("name", ""), "gpu": None, "disks": [], "procs": [],
                      "sessions": [], "quotas": None, "github": None,
                      "shortcuts": extras.public_shortcuts(self.shortcuts),
                      "worldclocks": cfg.get("worldclocks")}

    def public_state(self) -> dict:
        media = self.state["media"]
        if media:  # muqova katta, u alohida xabarda faqat o'zgarganda yuboriladi
            media = {k: v for k, v in media.items() if k != "thumb"} | {"has_thumb": bool(media.get("thumb"))}
        return {"type": "state", **self.state, "media": media}

    async def _push_thumb(self):
        thumb = (self.state["media"] or {}).get("thumb")
        if thumb != self.thumb:
            self.thumb = thumb
            await self.broadcast({"type": "thumb", "data": thumb})

    async def watch_state(self):
        """Tez o'zgaradigan holat har 2 soniyada, sekinlari o'z jadvali bo'yicha yangilanadi."""
        import aiohttp
        w = self.cfg["weather"]
        due = {"weather": 0.0, "quotas": 0.0, "github": 0.0, "sessions": 0.0, "disks": 0.0}
        every = {"weather": 900, "quotas": 60, "github": 300, "sessions": 5, "disks": 60}
        tick = 0
        async with aiohttp.ClientSession() as http:
            while True:
                now = time.monotonic()
                try:
                    if now >= due["weather"]:
                        res = await system.weather(http, w["lat"], w["lon"])
                        self.state["weather"] = res or self.state["weather"]
                        due["weather"] = now + (every["weather"] if res else 60)
                    if now >= due["quotas"]:
                        due["quotas"] = now + every["quotas"]
                        self.state["quotas"] = await extras.quotas(http, self.cfg["quotas_url"])
                    if now >= due["github"]:
                        due["github"] = now + every["github"]
                        res = await asyncio.to_thread(extras.github, self.cfg.get("github_user"))
                        self.state["github"] = res or self.state["github"]
                    if now >= due["sessions"]:
                        due["sessions"] = now + every["sessions"]
                        self.state["sessions"] = await asyncio.to_thread(extras.sessions)
                    if now >= due["disks"]:
                        due["disks"] = now + every["disks"]
                        self.state["disks"] = await asyncio.to_thread(extras.disks)
                    self.state["stats"] = await asyncio.to_thread(self.stats.read)
                    self.state["media"] = await self.media.read()
                    if tick % 2 == 0:
                        self.state["gpu"] = await asyncio.to_thread(extras.gpu)
                        self.state["procs"] = await asyncio.to_thread(self.procs.top)
                    tick += 1
                    if self.clients:
                        await self._push_thumb()
                        await self.broadcast(self.public_state())
                except Exception:
                    log.exception("holatni o'qishda xato")
                await asyncio.sleep(2)

    async def command(self, ev: dict):
        kind = ev.get("t")
        if kind == "media":
            await self.media.control(str(ev.get("a")))
            await asyncio.sleep(0.3)
            self.state["media"] = await self.media.read()
            await self._push_thumb()
            await self.broadcast(self.public_state())
        elif kind == "volume":
            await asyncio.to_thread(screen.press, {"up": "volup", "down": "voldown", "mute": "mute"}.get(ev.get("a"), ""))
        elif kind == "shortcut":
            ok = await asyncio.to_thread(extras.run_shortcut, self.shortcuts, str(ev.get("id")))
            log.info("tezkor tugma %s: %s", ev.get("id"), ok)

    async def broadcast(self, msg: dict):
        data = json.dumps(msg, ensure_ascii=False)
        for ws in list(self.clients):
            try:
                await ws.send_str(data)
            except ConnectionError:
                self.clients.discard(ws)

    def remember(self, item: dict):
        self.history.append(item)
        del self.history[:-50]

    async def watch_notifications(self):
        interval = float(self.cfg.get("notify_poll_seconds", 1.5))
        log.info("bildirishnomalar kuzatilmoqda (oxirgi tartib raqami %s)", self.watcher.last_order)
        while True:
            try:
                new = await asyncio.to_thread(self.watcher.poll)
                for n in new:
                    item = n.to_dict()
                    self.remember(item)
                    log.info("bildirishnoma: %s | %s", n.app, n.title)
                    await self.broadcast({"type": "notification", "item": item})
            except Exception:  # baza vaqtincha band bo'lishi mumkin
                log.exception("bildirishnomalarni o'qishda xato")
            await asyncio.sleep(interval)


# ---------------------------------------------------------------- himoya
@web.middleware
async def auth(request: web.Request, handler):
    token = request.app["cfg"]["token"]
    given = request.query.get("k") or request.cookies.get("pg") or request.headers.get("X-PanelGo-Key")
    if request.path == "/pg-ping":  # telefon ilovasi kompyuterni tarmoqdan topishi uchun; hech narsa oshkor qilmaydi
        return web.Response(text="PanelGo", headers={"Access-Control-Allow-Origin": "*"})
    if request.path.startswith(("/static/", "/manifest.json", "/sw.js")) or given == token:
        resp = await handler(request)
        if request.path.startswith("/static/") and isinstance(resp, web.StreamResponse) and not resp.prepared:
            resp.headers["Cache-Control"] = "no-cache"  # yangilanishdan keyin telefon eski faylni ushlab qolmasin
        if request.query.get("k") == token and isinstance(resp, web.StreamResponse) and not resp.prepared:
            resp.set_cookie("pg", token, max_age=10 * 365 * 24 * 3600, httponly=True, samesite="Lax")
        return resp
    if request.remote in ("127.0.0.1", "::1") and request.path.startswith("/api/notify"):
        return await handler(request)  # shu kompyuterdagi skriptlar kalitsiz yubora oladi
    return web.Response(status=401, text="PanelGo: kalit kerak. Manzilni agent oynasidan oling.")


# ---------------------------------------------------------------- marshrutlar
async def index(request: web.Request):
    return web.FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


async def api_info(request: web.Request):
    cfg = request.app["cfg"]
    return web.json_response({
        "host": socket.gethostname(),
        "monitors": [m.to_dict() for m in screen.list_monitors()],
        "addresses": lan_addresses(),
        "port": cfg["port"],
    })


async def api_notifications(request: web.Request):
    return web.json_response(request.app["hub"].history)


async def api_notify(request: web.Request):
    """Boshqa dasturlar (ESP32, skriptlar) o'z xabarini yuborishi uchun."""
    try:
        body = await request.json()
    except json.JSONDecodeError:
        body = {"text": await request.text()}
    item = {"id": int(time.time() * 1000), "app": str(body.get("app", "PanelGo")),
            "app_id": "custom", "title": str(body.get("title", "")), "text": str(body.get("text", "")),
            "time": time.time()}
    hub: Hub = request.app["hub"]
    hub.remember(item)
    await hub.broadcast({"type": "notification", "item": item})
    return web.json_response({"ok": True})


async def ws_events(request: web.Request):
    ws = web.WebSocketResponse(heartbeat=20)
    await ws.prepare(request)
    hub: Hub = request.app["hub"]
    hub.clients.add(ws)
    await ws.send_json({"type": "history", "items": hub.history})
    await ws.send_str(json.dumps(hub.public_state(), ensure_ascii=False))
    if hub.thumb:
        await ws.send_json({"type": "thumb", "data": hub.thumb})
    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    await hub.command(json.loads(msg.data))
                except Exception:
                    log.exception("buyruqni bajarishda xato")
    finally:
        hub.clients.discard(ws)
    return ws


def prepare_extended(phone: tuple[int, int]):
    """Kengaytma rejimi uchun: virtual monitor o'chiq bo'lsa yoqadi, o'lchamini telefonga moslaydi."""
    mons = screen.list_monitors()
    virtual = next((m for m in mons if m.virtual), None)
    if virtual is None and len(mons) == 1:
        # Virtual Display Driver o'rnatilgan, lekin Windows "faqat shu ekran" rejimida
        subprocess.run([r"C:\Windows\System32\DisplaySwitch.exe", "/extend"], check=False)
        time.sleep(3)
        mons = screen.list_monitors()
        virtual = next((m for m in mons if m.virtual), None)
    if virtual is not None:
        best = display_mode.best_mode(virtual.device, *phone)
        if best and (virtual.width, virtual.height) != best:
            display_mode.set_mode(virtual.device, *best)
            time.sleep(1)


async def ws_screen(request: web.Request):
    """Bitta telefon uchun ekran oqimi: kadrlar ikkilik xabar, boshqaruv JSON."""
    cfg = request.app["cfg"]["screen"]
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=4 * 1024 * 1024)
    await ws.prepare(request)

    state = {"mode": request.query.get("mode", "mirror"), "width": int(cfg["max_width"]),
             "quality": int(cfg["quality"]), "fps": float(cfg["fps"]), "force": True}
    phone = (int(request.query.get("w", 1280)), int(request.query.get("h", 720)))
    monitors: list[screen.Monitor] = []

    async def choose():
        if state["mode"] == "extend":
            await asyncio.to_thread(prepare_extended, phone)
        monitors[:] = await asyncio.to_thread(screen.list_monitors)
        state["mon"] = screen.pick_monitor(state["mode"], monitors)

    await choose()
    grabber = screen.Grabber()

    async def send_meta():
        m = state["mon"]
        await ws.send_json({"type": "meta", "mode": state["mode"], "monitor": m.to_dict() if m else None,
                            "monitors": [x.to_dict() for x in monitors]})

    async def frames():
        while not ws.closed:
            started = time.perf_counter()
            mon = state["mon"]
            if mon is not None:
                try:
                    frame = await asyncio.to_thread(grabber.grab, mon, state["width"], state["quality"], state["force"])
                    state["force"] = False
                    if state.get("blocked"):
                        state["blocked"] = False
                        await ws.send_json({"type": "unblocked"})
                    if frame:
                        await ws.send_bytes(frame)
                except ConnectionError:
                    break
                except Exception as exc:  # odatda: kompyuter qulflangan (BitBlt rad etiladi)
                    if not state.get("blocked"):
                        state["blocked"] = True
                        log.warning("ekranni olib bo'lmadi: %s", exc)
                        await ws.send_json({"type": "blocked"})
                    grabber.reset()
                    state["force"] = True
                    await asyncio.sleep(1)
            delay = 1 / max(state["fps"], 1) - (time.perf_counter() - started)
            await asyncio.sleep(max(delay, 0.005))

    await send_meta()
    task = asyncio.create_task(frames())
    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            ev = json.loads(msg.data)
            kind = ev.get("t")
            mon = state["mon"]
            if kind == "mode":
                state["mode"] = ev.get("mode", "mirror")
                await choose()
                state["force"] = True
                grabber.reset()
                await send_meta()
            elif kind == "quality":
                state["width"] = int(ev.get("width", state["width"]))
                state["quality"] = int(ev.get("quality", state["quality"]))
                state["fps"] = float(ev.get("fps", state["fps"]))
                state["force"] = True
            elif mon is None:
                continue
            elif "x" in ev and not all(isinstance(ev.get(k), (int, float)) for k in ("x", "y")):
                continue  # ekran hali chizilmagan paytdagi teginish
            elif kind in ("move", "down", "up", "click"):
                await asyncio.to_thread(screen.pointer, mon, kind, ev["x"], ev["y"], ev.get("b", "left"))
            elif kind == "scroll":
                await asyncio.to_thread(screen.scroll, mon, ev["x"], ev["y"], int(ev.get("d", 0)))
            elif kind == "text":
                await asyncio.to_thread(screen.type_text, str(ev.get("v", "")))
            elif kind == "key":
                await asyncio.to_thread(screen.press, str(ev.get("v", "")))
    finally:
        task.cancel()
    return ws


async def on_startup(app: web.Application):
    loop = asyncio.get_running_loop()
    default = loop.default_exception_handler

    def quiet(lp, ctx):  # telefon ulanishni uzganda Windows chiqaradigan zararsiz xato
        if isinstance(ctx.get("exception"), ConnectionResetError):
            return
        default(ctx)

    loop.set_exception_handler(quiet)
    app["watch"] = asyncio.create_task(app["hub"].watch_notifications())
    app["state"] = asyncio.create_task(app["hub"].watch_state())


async def on_cleanup(app: web.Application):
    app["watch"].cancel()
    app["state"].cancel()


def make_app(cfg: dict) -> web.Application:
    app = web.Application(middlewares=[auth])
    app["cfg"] = cfg
    app["hub"] = Hub(cfg)
    app.router.add_get("/", index)
    app.router.add_get("/pg-ping", lambda r: web.Response(text="PanelGo"))
    app.router.add_get("/api/info", api_info)
    app.router.add_get("/api/notifications", api_notifications)
    app.router.add_post("/api/notify", api_notify)
    app.router.add_get("/ws", ws_events)
    app.router.add_get("/ws/screen", ws_screen)
    app.router.add_static("/static/", WEB)
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    return app


def main():
    handlers = [logging.FileHandler(ROOT.parent / "panelgo.log", encoding="utf-8")]
    if sys.stderr is not None:  # pythonw (fonda) ishlaganda konsol yo'q
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)
    cfg = load_config()
    links = [f"http://{ip}:{cfg['port']}/?k={cfg['token']}" for ip in lan_addresses()]
    (ROOT.parent / "link.txt").write_text("\n".join(links) + "\n", encoding="utf-8")
    print("\nPanelGo ishga tushdi. Telefonda Chrome'da shu manzilni oching:")
    for ip in lan_addresses() or ["<kompyuter-IP>"]:
        print(f"  http://{ip}:{cfg['port']}/?k={cfg['token']}")
    print()
    web.run_app(make_app(cfg), host="0.0.0.0", port=cfg["port"], print=None, access_log=None)


if __name__ == "__main__":
    main()
