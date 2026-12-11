<p align="center">
  <img src="docs/banner.png" alt="PanelGo: an old Android phone as a live control panel for a Windows PC" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Asil2004/PanelGo/releases/latest"><img alt="Download APK" src="https://img.shields.io/github/v/release/Asil2004/PanelGo?label=Android%20APK&color=3ddc97"></a>
  <img alt="Windows 10/11" src="https://img.shields.io/badge/PC-Windows%2010%20%2F%2011-0078d4">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776ab">
  <img alt="Android 7+" src="https://img.shields.io/badge/phone-Android%207%2B-34a853">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-lightgrey"></a>
</p>

<p align="center"><b>English</b> · <a href="README.uz.md">O'zbekcha</a></p>

**PanelGo** turns the old Android phone in your drawer into a live, always-on panel next to your Windows PC. Swipe between 12 pages: a big clock with weather, now-playing media with controls, CPU/GPU/RAM/network graphs, your Windows notifications as they arrive, a touch-controlled second screen, one-tap shortcuts, AI usage limits, a pomodoro timer, world clocks and more.

Everything stays on your Wi-Fi. No cloud account, no app store, no tracking.

> The interface is currently in Uzbek. English and other languages are welcome contributions.

## Screenshots

| Home | System |
|---|---|
| ![Home: clock, weather, media, CPU/GPU/RAM/network](docs/screenshots/home.png) | ![System: CPU, GPU, memory, disks and network graphs](docs/screenshots/system.png) |
| **Shortcuts** | **AI usage limits** |
| ![Shortcut deck: apps, media keys, lock, sleep](docs/screenshots/deck.png) | ![Claude and Antigravity usage limits](docs/screenshots/ai.png) |
| **World** | **Focus** |
| ![World clocks, hourly forecast, calendar](docs/screenshots/world.png) | ![Pomodoro timer and notes](docs/screenshots/focus.png) |

## Features

- **Live notifications.** Every Windows toast (Telegram, Outlook, Claude and so on) appears on the phone instantly, with vibration.
- **Second screen**, in two modes:
  - **Mirror:** see your main display and control it by touch.
  - **Extend:** the phone becomes a real extra monitor through a virtual display driver.
- **System at a glance.** CPU, GPU (NVIDIA), RAM, disks, network graphs and the top processes.
- **Media.** Album art, progress, play/pause, next/previous and volume for whatever is playing in Windows.
- **Shortcut deck.** Launch apps, take a screenshot, mute, lock or sleep the PC. Commands are defined on the PC; the phone only sends an id.
- **AI usage limits.** Claude (from your Claude Code sign-in) and Antigravity, read locally.
- **Developer page.** Active Claude Code sessions, GitHub notifications, open PRs and your top repositories.
- **Extras.** 7-day and hourly weather, world clocks, calendar, pomodoro timer and a quick note.
- **Android app.** Fullscreen and landscape, keeps the screen on, starts with the phone, and finds your PC on the network by itself.

## Why PanelGo? (vs PhoneBox)

[PhoneBox](https://github.com/ersinkoc/phonebox) is the best-known project in this space, and a great one. PanelGo takes a different angle: it puts your **Windows PC itself** on the phone, not only widgets about it.

| | PanelGo | PhoneBox |
|---|---|---|
| **Windows notifications on the phone** | ✅ Every Windows toast (Telegram, Outlook, Claude…) appears instantly, with vibration | ❌ Only its own alerts and webhook pushes |
| **Second screen: mirror + touch** | ✅ See the PC screen and control it by touch | ❌ |
| **Second screen: extend** | ✅ The phone becomes a real extra monitor through a virtual display | ❌ |
| **Connecting** | ✅ Finds the PC on your Wi-Fi by itself, and recovers when the IP or network changes | Wi-Fi is off by default; enable it, then pair with a QR code |
| **Size** | ✅ 53 KB APK, a small Python agent | 3.7 MB APK, 50–70 MB agent download |
| **Hackability** | ✅ Plain Python + HTML/JS that one person can read end to end | Large C#/.NET + JavaScript codebase |
| **Platforms** | Windows only | ✅ Windows, macOS, Linux |
| **Widgets and integrations** | 12 fixed pages | ✅ Layout editor, dozens of widgets, Home Assistant, MQTT, OBS, printers, Slack, Discord, add-ons |
| **AI providers** | Claude, Antigravity | ✅ Claude, Codex, Grok, Antigravity, Vibe; sessions from many tools and WSL |
| **Pairing security** | Random key in the link | ✅ QR pairing with a check code |
| **Maturity** | New (v0.1) | ✅ Mature, large community |

**Choose PanelGo** if you want your Windows notifications and a touch-controlled second screen on an old phone, with as little setup as possible.

**Choose PhoneBox** if you want a richly customisable dashboard on any OS.

<sub>Compared with PhoneBox v0.11.0 and its public documentation, December 2026. Corrections are welcome.</sub>

## How it works

```
Windows PC                                       Android phone (same Wi-Fi)
┌───────────────────────────┐   HTTP + WebSocket  ┌──────────────────────┐
│ PanelGo agent (Python)    │ ◄─────────────────► │ PanelGo app (WebView) │
│ · notifications database  │   token-protected   │ or any browser        │
│ · screen capture + input  │                     └──────────────────────┘
│ · psutil, media, weather  │
└───────────────────────────┘
```

A small Python agent ([aiohttp](https://docs.aiohttp.org/)) serves the panel and streams data over WebSockets. It watches the Windows notification database read-only, captures the screen with `mss`, injects touches with `SendInput`, and reads media sessions through WinRT.

## Quick start

**On the PC** (Windows 10/11, Python 3.11+):

```powershell
git clone https://github.com/Asil2004/PanelGo.git
cd PanelGo
py -3 -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m panelgo.agent
```

The agent prints a link like `http://192.168.1.20:8800/?k=…` and saves it to `link.txt`. To start PanelGo with Windows:

```powershell
.\scripts\autostart.ps1 on
```

Allow TCP port 8800 on your private network in Windows Firewall if the phone can't connect.

**On the phone**, use one of these:

- **App:** install `PanelGo.apk` from [Releases](https://github.com/Asil2004/PanelGo/releases/latest) and enter the link from `link.txt` once.
- **Browser:** open the link in Chrome.

For the extended-display mode, see [virtual monitor setup](README.uz.md#kengaytma-rejimi-uchun-virtual-monitor).

## Privacy and security

- The panel works only on your local network. Every request needs a random key that lives only on your PC and phone.
- Notification text, screen frames and stats never leave your Wi-Fi.
- **AI limits:**
  - **Claude:** PanelGo reads Claude Code's sign-in file (`~/.claude/.credentials.json`) read-only, and asks Anthropic's usage endpoint at most once every 5 minutes. The token is never logged, refreshed or sent to the phone. This endpoint is undocumented and may change.
  - **Antigravity:** read from the IDE's local server on `127.0.0.1`.
- The Android app opens only private network addresses (10.x, 172.16–31.x, 192.168.x).

## Building the Android app

The APK builds without Gradle, using only the JDK and Android SDK build-tools:

```powershell
.\scripts\build-apk.ps1   # -> dist\PanelGo.apk
```

## Contributing

Issues and pull requests are welcome. Good first contributions:

- an English translation of the UI;
- AMD/Intel GPU support;
- more shortcut presets;
- macOS or Linux agents.

If PanelGo gave your old phone a second life, a ⭐ helps others find it.

## License

[MIT](LICENSE). The bundled virtual display driver in `drivers/vdd` is © its authors, under its own [MIT license](drivers/vdd/LICENSE.txt).
