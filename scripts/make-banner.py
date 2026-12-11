"""README va GitHub ijtimoiy ko'rinishi uchun banner (1280x640) yasaydi: docs/banner.png."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
W, H = 1280, 640


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for name in (["segoeuib.ttf", "arialbd.ttf"] if bold else ["segoeui.ttf", "arial.ttf"]):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def phone(shot: Path, width: int) -> Image.Image:
    """Skrinshotni yotiq telefon ramkasiga joylaydi."""
    img = Image.open(shot).convert("RGB")
    h = round(width * img.height / img.width)
    img = img.resize((width, h), Image.LANCZOS)
    pad = round(width * 0.035)
    frame = Image.new("RGBA", (width + pad * 2, h + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(frame)
    d.rounded_rectangle([0, 0, frame.width - 1, frame.height - 1], radius=pad * 2, fill=(22, 26, 32, 255),
                        outline=(70, 78, 90, 255), width=3)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius=pad, fill=255)
    frame.paste(img, (pad, pad), mask)
    return frame


def main():
    bg = Image.new("RGB", (W, H), (6, 8, 11))
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse([-200, -260, 620, 420], fill=(20, 90, 80))
    g.ellipse([700, 260, 1500, 900], fill=(40, 40, 110))
    bg = Image.blend(bg, glow.filter(ImageFilter.GaussianBlur(160)), 0.55)
    out = bg.convert("RGBA")

    # orqadagi ikkinchi telefon (tizim) va oldingi telefon (bosh sahifa)
    back = phone(SHOTS / "system.png", 520).rotate(6, resample=Image.BICUBIC, expand=True)
    front = phone(SHOTS / "home.png", 600).rotate(-4, resample=Image.BICUBIC, expand=True)
    for img, pos in ((back, (800, 40)), (front, (668, 262))):
        shadow = Image.new("RGBA", out.size, (0, 0, 0, 0))
        shadow.paste((0, 0, 0, 170), (pos[0] + 18, pos[1] + 28), img.split()[3])
        out = Image.alpha_composite(out, shadow.filter(ImageFilter.GaussianBlur(22)))
        out.alpha_composite(img, pos)

    d = ImageDraw.Draw(out)
    d.ellipse([72, 104, 96, 128], fill=(61, 220, 151))
    d.text((110, 84), "PanelGo", font=font(76, True), fill=(238, 242, 246))
    d.text((74, 196), "Turn an old Android phone into a", font=font(34), fill=(200, 208, 218))
    d.text((74, 240), "live control panel for your Windows PC", font=font(34), fill=(200, 208, 218))
    y = 320
    for line in ("Notifications  ·  Second screen", "System stats  ·  Media  ·  Shortcuts",
                 "AI usage limits  ·  Weather  ·  Clocks"):
        d.text((76, y), line, font=font(26), fill=(138, 148, 163))
        y += 40
    d.rounded_rectangle([74, 470, 430, 520], radius=25, fill=(18, 60, 48), outline=(61, 220, 151), width=2)
    d.text((98, 478), "Python  ·  Android  ·  MIT", font=font(26, True), fill=(160, 240, 205))
    out.convert("RGB").save(ROOT / "docs" / "banner.png", optimize=True)
    print(ROOT / "docs" / "banner.png")


if __name__ == "__main__":
    main()
