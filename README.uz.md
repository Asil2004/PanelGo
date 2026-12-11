# PanelGo

<p><a href="README.md">English</a> · <b>O'zbekcha</b></p>

PanelGo eski Android telefonni kompyuter yonidagi panelga aylantiradi. Telefon yotiq holatda, to'liq ekranda ishlaydi. Sahifalar barmoq bilan suriladi yoki pastdagi nuqtalar bilan almashtiriladi:

- **Bosh sahifa.** Unda quyidagilar bor:
  - katta soat va sana;
  - ob-havo (Open-Meteo; joyi `config.json`dagi `weather` bo'limida);
  - kompyuterda ijro etilayotgan musiqa: muqova, o'tkazish va ovoz;
  - CPU, RAM, disk va tarmoq grafiklari.
- **Bildirishnomalar.** Windows'da chiqqan har bir xabar (Telegram, Claude, Antigravity va boshqalar) telefonda darhol ko'rinadi. Telefon titraydi.
- **Ikkinchi ekran.** Ikki rejimi bor:
  - **Nusxa:** asosiy ekranni telefonda ko'rsatadi va telefondan boshqarish mumkin.
  - **Kengaytma:** telefon alohida virtual monitorga aylanadi va ish stoli unga cho'ziladi.
- **AI limitlari.** Claude va Antigravity'ning 5 soatlik va haftalik limitlari (pastda batafsil).
- **Boshqa sahifalar:** AI sessiyalari va GitHub, tizim grafiklari, jarayonlar, tezkor tugmalar, musiqa, fokus (pomodoro va eslatma), dunyo soatlari va ob-havo.

Telefonda sahifa Chrome'da yoki PanelGo Android ilovasida ochiladi (pastda). Telefon bilan kompyuter orasidagi ma'lumot faqat uydagi Wi-Fi ichida yuradi.

## Nega PanelGo? (PhoneBox bilan taqqoslash)

Bu sohadagi eng mashhur loyiha [PhoneBox](https://github.com/ersinkoc/phonebox), u juda yaxshi loyiha. PanelGo boshqacha yo'l tutadi: telefonga kompyuter haqidagi vidjetlarni emas, **Windows kompyuterning o'zini** olib chiqadi.

| | PanelGo | PhoneBox |
|---|---|---|
| **Windows bildirishnomalari telefonda** | ✅ Har bir Windows xabari (Telegram, Outlook, Claude…) darhol chiqadi va telefon titraydi | ❌ Faqat o'z ogohlantirishlari va webhook xabarlari |
| **Ikkinchi ekran: nusxa va boshqarish** | ✅ Kompyuter ekranini ko'rib, barmoq bilan boshqarish | ❌ |
| **Ikkinchi ekran: kengaytma** | ✅ Telefon virtual monitor orqali haqiqiy qo'shimcha ekranga aylanadi | ❌ |
| **Ulanish** | ✅ Kompyuterni Wi-Fi'dan o'zi topadi, IP yoki tarmoq o'zgarsa o'zi tiklanadi | Wi-Fi sukut bo'yicha o'chiq: yoqish va QR kod bilan juftlash kerak |
| **Hajmi** | ✅ APK 53 KB, kichik Python agent | APK 3,7 MB, agent 50–70 MB |
| **O'zgartirish osonligi** | ✅ Oddiy Python va HTML/JS, bitta odam to'liq tushuna oladi | Katta C#/.NET va JavaScript loyihasi |
| **Til** | ✅ O'zbekcha | Inglizcha |
| **Tizimlar** | Faqat Windows | ✅ Windows, macOS, Linux |
| **Vidjetlar va integratsiyalar** | 12 ta tayyor sahifa | ✅ Sahifa muharriri, o'nlab vidjetlar, Home Assistant, MQTT, OBS, printerlar, Slack, Discord, qo'shimchalar |
| **AI xizmatlari** | Claude, Antigravity | ✅ Claude, Codex, Grok, Antigravity, Vibe; ko'p vositalar va WSL sessiyalari |
| **Juftlash xavfsizligi** | Havoladagi tasodifiy kalit | ✅ QR kod va tekshiruv kodi |
| **Yetuklik** | Yangi (v0.1) | ✅ Yetuk, katta jamoa |

**PanelGo'ni tanlang,** agar eski telefonda Windows bildirishnomalari va barmoq bilan boshqariladigan ikkinchi ekran kerak bo'lsa, sozlashni esa iloji boricha kam qilmoqchi bo'lsangiz.

**PhoneBox'ni tanlang,** agar istalgan tizimda keng sozlanadigan panel kerak bo'lsa.

<sub>PhoneBox v0.11.0 va uning ochiq hujjatlari bilan taqqoslangan, 2026-yil dekabr. Xatolik bo'lsa, tuzatishlar qabul qilinadi.</sub>

## AI limitlari qayerdan olinadi

Ikkalasi ham faqat shu kompyuterdagi manbalardan o'qiladi, alohida dastur kerak emas.

- **Claude.** Claude Code kirish kalitini `~/.claude/.credentials.json` faylida saqlaydi. PanelGo bu faylni faqat o'qiydi va shu kalit bilan Anthropic'ning foydalanish manzilidan limitlarni so'raydi, 5 daqiqada bir martadan ko'p emas. Kalit jurnalga yozilmaydi va telefonga yuborilmaydi. PanelGo kalitni o'zi yangilamaydi: muddati o'tsa, kartada shu yoziladi va terminalda `claude` ishga tushirilgach o'zi tiklanadi. Claude Code desktop ilovasi bu faylni yangilamaydi. Bu manzil Anthropic tomonidan hujjatlashtirilmagan, shuning uchun kelajakda o'zgarishi mumkin.
- **Antigravity.** Antigravity'ning ichki serveri `~/.gemini/antigravity/daemon/hub_*.json` faylida o'z porti va ichki kalitini e'lon qiladi. PanelGo shu serverdan (`127.0.0.1`) limitlarni so'raydi. Antigravity yopiq bo'lsa, oxirgi ma'lum qiymat ko'rsatiladi.

## O'rnatish (Windows 10/11)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
New-NetFirewallRule -DisplayName 'PanelGo (Private)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8800 -Profile Private
```

Wi-Fi tarmog'i **Private** bo'lishi kerak: Sozlamalar → Tarmoq → Wi-Fi → tarmoq nomi → "Private network".

### Kengaytma rejimi uchun virtual monitor

[Virtual Display Driver](https://github.com/VirtualDrivers/Virtual-Display-Driver) ishlatiladi. U MIT litsenziyali va SignPath imzoli. Drayver `drivers\vdd` papkasida turibdi. O'rnatish uchun:

```powershell
.\scripts\virtual-display.ps1 install
```

Kengaytma rejimi tanlanganda PanelGo ikki ishni o'zi qiladi:

- monitor o'chiq bo'lsa, ekranni "Kengaytirish" rejimiga o'tkazadi;
- o'lchamni telefonga moslaydi.

## Ishga tushirish

```powershell
.\.venv\Scripts\python.exe -m panelgo.agent
```

Konsolda `http://<IP>:8800/?k=<kalit>` ko'rinishidagi manzil chiqadi, u `link.txt` faylida ham saqlanadi. Shu manzilni telefonda Chrome'da oching. Kalit bir marta kiritiladi va keyin eslab qolinadi. Chrome menyusidagi "Bosh ekranga qo'shish" orqali sahifani ilovadek ochish mumkin.

Windows'ga kirganda fonda o'zi ishga tushishi uchun:

```powershell
.\scripts\autostart.ps1 on
```

## Android ilova (APK)

Chrome o'rniga PanelGo ilovasini o'rnatsa bo'ladi (Android 7.0+). U doim to'liq ekran va yotiq holatda ishlaydi, ekranni o'chirmaydi va telefon yoqilganda o'zi ochiladi. Kompyuterning IP manzili o'zgarsa, ilova uni Wi-Fi tarmog'idan o'zi qidirib topadi. Ilova faqat uydagi tarmoq manzillarini (10.x, 172.16–31.x, 192.168.x) ochadi.

Yig'ish uchun JDK va Android SDK (build-tools, platforms) kerak, Gradle kerak emas:

```powershell
.\scripts\build-apk.ps1
```

Natija `dist\PanelGo.apk` faylida bo'ladi. Birinchi yig'ishda `android\panelgo.keystore` imzolash kaliti yaratiladi. Uni saqlab qo'ying: keyingi yangilanishlar shu kalit bilan imzolanmasa, telefon ularni o'rnatmaydi. Telefonga o'rnatish:

```powershell
adb install -r dist\PanelGo.apk
```

Birinchi ochilganda ilova `link.txt` faylidagi manzilni so'raydi. Uni USB orqali avtomatik ham berish mumkin:

```powershell
adb shell am start -n uz.panelgo.app/.MainActivity --es url "<link.txt dagi manzil>"
```

## Telefonda boshqarish (Ekran oynasi)

| Harakat | Natija |
|---|---|
| Bir marta tegish | Chap tugma bilan bosish |
| Uzoq bosish | O'ng tugma |
| Sudrash | Belgilash yoki oynani surish |
| Ikki barmoq bilan yuqori/pastga | Aylantirish (scroll) |
| ⌨️ tugmasi | Telefon klaviaturasi orqali yozish |

Sifat tanlovi: **Tez** (960px), **O'rtacha** (1280px), **Aniq** (1600px).

## Boshqa dasturlardan xabar yuborish

Shu kompyuterdagi skriptlar kalitsiz yubora oladi:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8800/api/notify -ContentType 'application/json' -Body '{"app":"Build","title":"Tayyor","text":"Loyiha yig''ildi"}'
```

## Sozlamalar (`config.json`)

| Kalit | Ma'nosi |
|---|---|
| `port` | Server porti (8800) |
| `token` | Kirish kaliti. O'chirib qo'ysangiz, yangisi yaratiladi |
| `ignore_apps` | Ko'rsatilmaydigan ilovalar, masalan `["Snipping Tool"]` |
| `screen.fps`, `screen.max_width`, `screen.quality` | Boshlang'ich ekran sozlamalari |

## Qanday ishlaydi

- `panelgo/notifications.py` Windows'ning bildirishnomalar bazasini (`wpndatabase.db`) faqat o'qish rejimida kuzatadi.
- `panelgo/screen.py` ekranni `mss` bilan oladi, JPEG qiladi va WebSocket orqali yuboradi. Telefondan kelgan teginishlarni `SendInput` orqali sichqoncha va klaviaturaga aylantiradi.
- `panelgo/system.py` tizim yuklamasini (`psutil`), Windows media boshqaruvini (`winrt`) va ob-havoni o'qiydi.
- `panelgo/display_mode.py` virtual monitor o'lchamini telefonga moslaydi.
- `panelgo/quotas.py` Claude va Antigravity limitlarini o'qiydi.
- `panelgo/extras.py` GPU, disklar, jarayonlar, Claude Code sessiyalari, GitHub (`gh` CLI) va tezkor tugmalar.
- `panelgo/web/` telefon uchun sahifa.
