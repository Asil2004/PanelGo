"""PanelGo ilova belgisini (mipmap PNG) yasaydi: qorong'i kartochka, katta soat chizig'i va yashil nuqta."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1] / "android" / "res"
SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def icon(size: int) -> Image.Image:
    s = size * 4  # silliq chiziqlar uchun katta chizib, keyin kichraytiramiz
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = s * 0.06
    d.rounded_rectangle([pad, pad, s - pad, s - pad], radius=s * 0.22, fill=(13, 17, 23, 255),
                        outline=(255, 255, 255, 40), width=max(2, s // 64))
    # ichki "ekran"
    x0, y0, x1, y1 = s * 0.2, s * 0.28, s * 0.8, s * 0.66
    d.rounded_rectangle([x0, y0, x1, y1], radius=s * 0.06, outline=(232, 236, 241, 255), width=max(3, s // 28))
    # grafik chizig'i
    pts = [(x0 + s * 0.06, y1 - s * 0.08), (s * 0.38, s * 0.5), (s * 0.48, s * 0.56), (s * 0.6, s * 0.4), (x1 - s * 0.06, s * 0.44)]
    d.line(pts, fill=(45, 212, 191, 255), width=max(3, s // 26), joint="curve")
    # tagidagi nuqtalar (sahifalar)
    for i, (dx, w) in enumerate([(-0.1, 0.12), (0.06, 0.035), (0.13, 0.035)]):
        cx = s * (0.5 + dx)
        d.rounded_rectangle([cx - s * w / 2, s * 0.74, cx + s * w / 2, s * 0.775], radius=s * 0.02,
                            fill=(232, 236, 241, 255) if i == 0 else (255, 255, 255, 90))
    # yashil "ulangan" nuqta, yorug'ligi bilan
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([s * 0.68, s * 0.14, s * 0.84, s * 0.30], fill=(61, 220, 151, 160))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(s * 0.03)))
    ImageDraw.Draw(img).ellipse([s * 0.71, s * 0.17, s * 0.81, s * 0.27], fill=(61, 220, 151, 255))
    return img.resize((size, size), Image.LANCZOS)


for name, size in SIZES.items():
    out = ROOT / f"mipmap-{name}" / "ic_launcher.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    icon(size).save(out)
    print(out)
