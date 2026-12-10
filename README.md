# PanelGo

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

Telefonga ilova o'rnatilmaydi. Hammasi Chrome'dagi oddiy sahifada ishlaydi. Ma'lumot faqat uydagi Wi-Fi ichida yuradi va internetga chiqmaydi.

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
- `panelgo/web/` telefon uchun sahifa.
