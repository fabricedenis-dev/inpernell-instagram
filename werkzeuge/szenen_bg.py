#!/usr/bin/env python3
"""Gezeichnete, helle Hintergründe für Steh-Sketche (flach, klare Konturen), je Szene eigene Bilder.
Aufruf: python werkzeuge/szenen_bg.py  ->  assets/sketche/szene_<name>_*.png"""
import os

from PIL import Image, ImageDraw

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys_font = None
W, H, S = 1080, 1920, 2
K = (40, 36, 32)


def _d(farbe=(253, 248, 222)):
    img = Image.new("RGBA", (W * S, H * S), farbe + (255,))
    return img, ImageDraw.Draw(img)


def r(d, x0, y0, x1, y1, f, rand=K, b=6, rad=0):
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=rad * S, fill=f, outline=rand, width=b * S if rand else 0)


def boden(d, y=1500):
    r(d, -10, y, W + 10, H + 10, (236, 196, 140), None)
    for i in range(1, 6):
        d.line([(-10 * S, (y + i * 80) * S), ((W + 10) * S, (y + i * 80) * S)], fill=(214, 172, 118), width=4 * S)
    d.line([(-10 * S, y * S), ((W + 10) * S, y * S)], fill=K, width=6 * S)


def lampe(d, x):
    d.line([(x * S, 0), (x * S, 250 * S)], fill=K, width=5 * S)
    d.polygon([((x - 70) * S, 330 * S), ((x + 70) * S, 330 * S), ((x + 34) * S, 250 * S), ((x - 34) * S, 250 * S)],
              fill=(120, 104, 90), outline=K)


def regal(d, x0, y0, x1, y1):
    r(d, x0, y0, x1, y1, (214, 170, 112))
    n = 4
    for i in range(n):
        ya = y0 + 16 + i * (y1 - y0 - 16) / n
        yb = y0 + (i + 1) * (y1 - y0 - 16) / n
        r(d, x0 + 16, ya, x1 - 16, yb, (250, 240, 214), K, 4)
        x = x0 + 30
        for j, f in enumerate(((236, 120, 90), (120, 170, 220), (250, 210, 110), (150, 200, 150), (236, 160, 190), (250, 250, 250))):
            bw = 22 + (j * 7 + i * 5) % 16
            if x + bw > x1 - 30:
                break
            r(d, x, ya + 18 + (j % 2) * 10, x + bw, yb - 2, f, K, 3)
            x += bw + 4


def wasserspender(d, x, y):
    r(d, x - 60, y - 330, x + 60, y, (250, 250, 250), K, 6, 10)
    r(d, x - 46, y - 520, x + 46, y - 330, (150, 205, 240), K, 6, 30)
    r(d, x - 30, y - 250, x - 8, y - 220, (230, 80, 70), K, 3)
    r(d, x + 8, y - 250, x + 30, y - 220, (90, 150, 230), K, 3)


def fenster(d, x0, y0, x1, y1):
    r(d, x0, y0, x1, y1, (200, 232, 250))
    for i, (hx, hh) in enumerate(((0.08, 0.5), (0.26, 0.72), (0.46, 0.44), (0.64, 0.8), (0.82, 0.56))):
        bx = x0 + (x1 - x0) * hx
        r(d, bx, y1 - (y1 - y0) * hh, bx + (x1 - x0) * 0.15, y1 - 6, (150, 196, 226), None)
    d.line([((x0 + x1) / 2 * S, y0 * S), ((x0 + x1) / 2 * S, y1 * S)], fill=K, width=6 * S)
    d.line([(x0 * S, (y0 + y1) / 2 * S), (x1 * S, (y0 + y1) / 2 * S)], fill=K, width=6 * S)
    r(d, x0, y0, x1, y1, None)


def tresen(d, x0, x1, y, text=None, font=None):
    r(d, x0, y, x1, H + 20, (226, 184, 124))
    r(d, x0 - 20, y - 46, x1 + 20, y, (240, 204, 150))
    if text:
        r(d, (x0 + x1) / 2 - 190, y + 90, (x0 + x1) / 2 + 190, y + 250, (236, 198, 142), K, 5)
        d.text(((x0 + x1) / 2 * S, (y + 170) * S), text, font=font, fill=K, anchor="mm")


def speichern(img, name):
    img.resize((W, H), Image.LANCZOS).save(os.path.join(HIER, "assets", "sketche", name + ".png"))


def hr_buero():
    import sys
    sys.path.insert(0, HIER)
    from bild import font
    f = font("h800", 150 * S)
    # Bewerberseite: Regal, Wasserspender, Tresen-Ecke rechts
    img, d = _d()
    boden(d)
    lampe(d, 120)
    regal(d, 60, 800, 430, 1500)
    wasserspender(d, 930, 1500)
    tresen(d, 700, 1300, 1260)
    r(d, 760, 1090, 960, 1214, (60, 64, 76), K, 6, 8)          # Bildschirm
    r(d, 846, 1214, 874, 1260, (60, 64, 76), K, 4)
    speichern(img, "szene_hr_a")
    # HR-Seite: Fenster, Lampe; Tresen als Vordergrund
    img, d = _d()
    boden(d)
    lampe(d, 900)
    fenster(d, 120, 620, 620, 1220)
    regal(d, 760, 900, 1040, 1500)
    speichern(img, "szene_hr_b")
    vg = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    dv = ImageDraw.Draw(vg)
    tresen(dv, 120, 960, 1400, "HR", f)
    r(dv, 180, 1250, 360, 1354, (60, 64, 76), K, 6, 8)
    speichern(vg, "szene_hr_b_vorn")


def restaurant():
    import sys
    sys.path.insert(0, HIER)
    from bild import font
    for name, seite in (("szene_restaurant_a", 0), ("szene_restaurant_b", 1)):
        img, d = _d((250, 232, 204))
        r(d, -10, 1180, W + 10, 1500, (176, 96, 70), None)                 # Wandvertäfelung
        d.line([(-10 * S, 1180 * S), ((W + 10) * S, 1180 * S)], fill=K, width=6 * S)
        boden(d)
        lampe(d, 260 if seite == 0 else 820)
        lampe(d, 760 if seite == 0 else 300)
        if seite == 0:
            fenster(d, 90, 600, 520, 1120)
            r(d, 660, 640, 1000, 1010, (50, 60, 56), K, 8, 8)             # Tafel
            f = font("h800", 46 * S)
            d.text((830 * S, 720 * S), "TAGESKARTE", font=f, fill=(250, 250, 240), anchor="mm")
            for i, w_ in enumerate((220, 180, 240)):
                d.line([((830 - w_ / 2) * S, (800 + i * 60) * S), ((830 + w_ / 2) * S, (800 + i * 60) * S)],
                       fill=(230, 230, 220), width=6 * S)
        else:
            regal(d, 80, 620, 420, 1180)
            r(d, 620, 660, 980, 1080, (250, 250, 250), K, 8)                # Bild
            d.ellipse([720 * S, 760 * S, 880 * S, 920 * S], fill=(240, 180, 90), outline=K, width=5 * S)
            r(d, 640, 980, 960, 1060, (120, 170, 110), None)
        speichern(img, name)
    vg = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    dv = ImageDraw.Draw(vg)
    r(dv, -20, 1560, W + 20, H + 20, (250, 250, 250), K, 6)                 # Tischdecke
    for x in range(0, W, 120):
        r(dv, x, 1566, x + 60, H + 20, (226, 80, 70), None)
    dv.ellipse([380 * S, 1500 * S, 700 * S, 1640 * S], fill=(255, 255, 255), outline=K, width=6 * S)   # Teller
    dv.ellipse([450 * S, 1520 * S, 630 * S, 1610 * S], fill=(236, 190, 110), outline=K, width=5 * S)
    r(dv, 820, 1430, 900, 1600, (200, 230, 245), K, 6, 10)                  # Glas
    speichern(vg, "szene_restaurant_vorn")


def praxis():
    import sys
    sys.path.insert(0, HIER)
    from bild import font
    f = font("h800", 74 * S)
    # Patient: Wartebereich mit Stühlen, Pflanze, Schild
    img, d = _d((232, 244, 246))
    boden(d)
    lampe(d, 200)
    r(d, 90, 640, 470, 900, (255, 255, 255), K, 8, 10)
    d.text((280 * S, 770 * S), "WARTEZIMMER", font=font("h800", 44 * S), fill=K, anchor="mm")
    d.polygon([(420 * S, 940 * S), (470 * S, 970 * S), (420 * S, 1000 * S)], fill=K)
    for x in (640, 860):                                                    # Stühle
        r(d, x, 1150, x + 170, 1330, (90, 160, 200), K, 6, 14)
        r(d, x - 10, 1330, x + 180, 1390, (70, 140, 184), K, 6, 10)
        r(d, x + 10, 1390, x + 30, 1500, (120, 120, 126), K, 4)
        r(d, x + 140, 1390, x + 160, 1500, (120, 120, 126), K, 4)
    speichern(img, "szene_praxis_a")
    # Empfang: Kreuz, Regal mit Akten; Tresen als Vordergrund
    img, d = _d((232, 244, 246))
    boden(d)
    lampe(d, 880)
    r(d, 130, 640, 370, 880, (255, 255, 255), K, 8, 16)
    r(d, 220, 680, 280, 840, (226, 60, 60), None)
    r(d, 170, 730, 330, 790, (226, 60, 60), None)
    regal(d, 660, 760, 1020, 1500)
    speichern(img, "szene_praxis_b")
    vg = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    dv = ImageDraw.Draw(vg)
    r(dv, 60, 1400, 1020, H + 20, (250, 250, 250))
    r(dv, 40, 1354, 1040, 1400, (120, 190, 220))
    dv.text((540 * S, 1560 * S), "ANMELDUNG", font=f, fill=(60, 120, 160), anchor="mm")
    r(dv, 150, 1230, 340, 1340, (60, 64, 76), K, 6, 8)
    speichern(vg, "szene_praxis_b_vorn")


if __name__ == "__main__":
    praxis()
    hr_buero()
    restaurant()
