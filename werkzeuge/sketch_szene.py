#!/usr/bin/env python3
"""Animierter Tisch-Sketch (Machart wie erfolgreiche Strichmännchen-Cartoons, Analyse 03.12.2026):
fester Raum, zwei Figuren sitzen sich seitlich am Tisch gegenüber, Armhaltung wechselt laufend mit weichen
Übergängen, mehrere Mundformen im Takt der Stimme, Mimik je Satz, Tränen, Schnitt bei jedem Sprecherwechsel,
kurze Reaktionsbilder des Zuhörers, Totale, Aufstehen, Rausgehen, Reinkommen und Hinsetzen.
Alles Vektor (2-fach überabgetastet). Stimmen, Ton und Abspann aus werkzeuge/sketch_dialog.py.
Aufruf: python werkzeuge/sketch_szene.py <sketch.json> [ziel.mp4]"""
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(HIER, "werkzeuge"))
import flat_cartoon as fc  # noqa: E402
import reel_design as rd  # noqa: E402
import sketch_dialog as sd  # noqa: E402
import topjob_video as tv  # noqa: E402
from bild import NAVY  # noqa: E402

W, H, FPS, SR, SS = 1080, 1920, 30, 48000, 2
K = (22, 22, 26)
HANDF = (60, 60, 66)
SITZ_X = 330                       # Abstand der Stühle von der Tischmitte
# Armhaltungen: (Oberarm, Unterarm) für den vorderen und den hinteren Arm; 0 = hängt, positiv = nach vorn
POSEN = {
    "ruhe": ((22, 82), (16, 78)),
    "verschraenkt": ((38, 118), (44, 108)),
    "geste": ((58, 150), (16, 78)),
    "beide": ((62, 148), (48, 138)),
    "zeigen": ((84, 92), (16, 78)),
    "hoch": ((150, 172), (16, 78)),
    "jubel": ((150, 172), (140, 168)),
    "kopf": ((34, 186), (16, 78)),
    "tisch": ((52, 92), (46, 90)),
    "abwehr": ((72, 122), (64, 118)),
}
MIMIK = {   # Brauen-Neigung (positiv = innen tief/böse), Brauen-Höhe, Augen, Mund in Ruhe
    "neutral": (0, 0, "normal", "neutral"), "froh": (-4, 4, "normal", "laecheln"),
    "wut": (16, -2, "normal", "frown"), "traurig": (-14, 4, "normal", "frown"),
    "genervt": (8, -2, "halb", "neutral"), "staunen": (-6, 14, "gross", "o"),
    "weinen": (-16, 4, "normal", "frown"), "selig": (-6, 4, "zu", "laecheln"),
    "skeptisch": (10, 2, "halb", "schief"),
}


class Kamera:
    def __init__(self, z, cx, cy, sy):
        self.z, self.cx, self.cy, self.sy = z, cx, cy, sy

    def p(self, x, y):
        return ((x - self.cx) * self.z + W / 2) * SS, ((y - self.cy) * self.z + self.sy) * SS

    def b(self, breite):
        return max(1, int(round(breite * self.z * SS)))


def linie(d, k, pts, b, f=K):
    q = [k.p(*a) for a in pts]
    d.line(q, fill=f, width=k.b(b), joint="curve")
    r = k.b(b) / 2
    for x, y in q:
        d.ellipse([x - r, y - r, x + r, y + r], fill=f)


def poly(d, k, pts, f, rand=K, b=5):
    q = [k.p(*a) for a in pts]
    d.polygon(q, fill=f)
    if rand:
        d.line(q + [q[0]], fill=rand, width=k.b(b), joint="curve")


def ell(d, k, cx, cy, rx, ry, f, rand=K, b=5):
    x0, y0 = k.p(cx - rx, cy - ry)
    x1, y1 = k.p(cx + rx, cy + ry)
    d.ellipse([x0, y0, x1, y1], fill=f, outline=rand, width=k.b(b) if rand else 0)


def bogen(d, k, cx, cy, rx, ry, a0, a1, b=5, f=K):
    pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / 14)),
            cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / 14))) for i in range(15)]
    linie(d, k, pts, b, f)


def raum(d, k):
    """Fester Raum in Weltkoordinaten: Wand, Boden, Bilder, Uhr, Pflanze, Tür."""
    poly(d, k, [(-3000, -3000), (3000, -3000), (3000, 0), (-3000, 0)], (247, 243, 232), None)
    poly(d, k, [(-3000, 0), (3000, 0), (3000, 1500), (-3000, 1500)], (196, 192, 186), None)
    poly(d, k, [(-3000, -26), (3000, -26), (3000, 0), (-3000, 0)], (226, 220, 206), None)
    linie(d, k, [(-3000, 0), (3000, 0)], 4, (120, 116, 110))
    poly(d, k, [(-900, 60), (900, 60), (1100, 420), (-1100, 420)], (214, 206, 196), None)          # Teppich
    for x, y, w, h, f in ((-150, -1010, 180, 220, (150, 172, 150)), (150, -960, 150, 180, (190, 200, 214))):
        poly(d, k, [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)],
             (255, 255, 255), K, 5)
        poly(d, k, [(x - w / 2 + 20, y + h / 2 - 20), (x - 10, y - 20), (x + 20, y + 20), (x + w / 2 - 20, y - 10),
                    (x + w / 2 - 20, y + h / 2 - 20)], f, None)
    ell(d, k, -620, -1000, 70, 70, (255, 255, 255), K, 6)                                         # Uhr
    linie(d, k, [(-620, -1000), (-620, -1045)], 5)
    linie(d, k, [(-620, -1000), (-590, -985)], 5)
    poly(d, k, [(-790, -150), (-690, -150), (-705, 0), (-775, 0)], (150, 110, 80), K, 5)           # Pflanze
    for a in (-60, -35, -12, 12, 36, 60):
        x1, y1 = -740 + 260 * math.sin(math.radians(a)), -150 - 330 * math.cos(math.radians(a))
        poly(d, k, [(-740, -150), ((-740 + x1) / 2 - 34, (-150 + y1) / 2), (x1, y1),
                    ((-740 + x1) / 2 + 34, (-150 + y1) / 2)], (96, 150, 84), (50, 96, 50), 4)
    poly(d, k, [(700, -820), (960, -820), (960, 0), (700, 0)], (150, 150, 146), K, 6)              # Tür
    ell(d, k, 730, -400, 12, 12, (230, 200, 90), K, 3)


def tisch(d, k):
    for x in (-170, 170):
        poly(d, k, [(x - 14, -330), (x + 14, -330), (x + 14, 0), (x - 14, 0)], (40, 40, 46), K, 4)
    poly(d, k, [(-215, -356), (215, -356), (215, -326), (-215, -326)], (222, 184, 130), K, 6)
    poly(d, k, [(-150, -372), (-40, -372), (-30, -356), (-160, -356)], (255, 255, 255), K, 4)       # Papier
    poly(d, k, [(40, -372), (150, -372), (160, -356), (30, -356)], (60, 62, 72), K, 4)             # Mappe


def stuhl(d, k, x, r):
    """r = Blickrichtung der sitzenden Figur (+1 nach rechts)."""
    g = (150, 150, 154)
    poly(d, k, [(x - r * 96, -560), (x - r * 66, -560), (x - r * 44, -250), (x - r * 78, -250)], g, K, 5)
    poly(d, k, [(x - r * 80, -262), (x + r * 100, -262), (x + r * 100, -236), (x - r * 80, -236)], g, K, 5)
    for a, b_ in ((-70, -96), (88, 104)):
        linie(d, k, [(x + r * a, -236), (x + r * b_, 0)], 7, (110, 110, 116))


def _arm(d, k, sx, sy, r, wo, wu, offen, farbe):
    lo, lu = 124, 112
    ex = sx + r * lo * math.sin(math.radians(wo))
    ey = sy + lo * math.cos(math.radians(wo))
    hx = ex + r * lu * math.sin(math.radians(wu))
    hy = ey + lu * math.cos(math.radians(wu))
    linie(d, k, [(sx, sy), (ex, ey), (hx, hy)], 9)
    ell(d, k, hx, hy, 15, 15, farbe, K, 3)
    if offen:                                            # Finger bei offenen Gesten
        for a in (-32, 0, 32):
            w = math.radians(wu + a)
            linie(d, k, [(hx, hy), (hx + r * 30 * math.sin(w), hy + 30 * math.cos(w))], 6, farbe)


def figur(d, k, f, z):
    """f: Aussehen, z: Zustand (x, r, pose (4 Winkel), steh 0..1, mimik, mund, blinzeln, nick, gang)."""
    x, r = z["x"], z["r"]
    steh = z.get("steh", 0.0)
    hueft_y = -262 - 138 * steh
    gang = z.get("gang")
    # Beine
    if steh < 1:
        knie = (x + r * 150 * (1 - steh), -256 * (1 - steh) + (-200) * steh)
        fuss = (x + r * 162 * (1 - steh), 0)
        for off in (0, 10):
            linie(d, k, [(x, hueft_y), (knie[0] + off * 0.3, knie[1]), (fuss[0] + off, 0), (fuss[0] + off + r * 36, 0)], 9)
    else:
        for i, ph in enumerate((0, math.pi)):
            s = 46 * math.sin(gang * 9 + ph) if gang is not None else (10 if i else -10)
            linie(d, k, [(x, hueft_y), (x + s * 0.5, -200), (x + s, 0), (x + s + r * 34, 0)], 9)
    neig = r * (6 + 6 * z.get("nick", 0)) * (1 - steh)       # leicht nach vorn gelehnt
    schulter = (x + neig, hueft_y - 226)
    wo1, wu1, wo2, wu2 = z["pose"]
    offen = z.get("offen", False)
    _arm(d, k, schulter[0] - r * 14, schulter[1] + 26, r, wo2, wu2, offen, HANDF)          # hinterer Arm
    # Oberkörper
    poly(d, k, [(schulter[0] - 40, schulter[1] + 6), (schulter[0] + 40, schulter[1] + 6), (x + 46, hueft_y + 6),
                (x - 46, hueft_y + 6)], f["farbe"], K, 6)
    if f.get("krawatte"):
        poly(d, k, [(schulter[0] + r * 14 - 9, schulter[1] + 12), (schulter[0] + r * 14 + 9, schulter[1] + 12),
                    (schulter[0] + r * 12 + 13, schulter[1] + 130), (schulter[0] + r * 12, schulter[1] + 150),
                    (schulter[0] + r * 12 - 13, schulter[1] + 130)], f["krawatte"], K, 3)
    if f.get("hoodie"):
        linie(d, k, [(schulter[0] + r * 8, schulter[1] + 20), (schulter[0] + r * 10, schulter[1] + 90)], 3, (240, 240, 240))
        linie(d, k, [(schulter[0] + r * 24, schulter[1] + 20), (schulter[0] + r * 26, schulter[1] + 90)], 3, (240, 240, 240))
    _arm(d, k, schulter[0] + r * 14, schulter[1] + 26, r, wo1, wu1, offen, HANDF)          # vorderer Arm
    # Kopf
    hx, hy = schulter[0] + r * 4, schulter[1] - 118 + 5 * z.get("nick", 0)
    haar = f.get("haar")
    hf = f.get("haar_farbe", (70, 50, 36))
    if haar == "lang":
        poly(d, k, [(hx - r * 30, hy - 112), (hx - r * 112, hy - 70), (hx - r * 124, hy + 150), (hx - r * 30, hy + 170),
                    (hx - r * 10, hy + 40)], hf, K, 6)
    ell(d, k, hx, hy, 98, 104, f["haut"], K, 7)
    if haar in ("kurz", "lang"):
        poly(d, k, [(hx + r * 70, hy - 66), (hx + r * 44, hy - 112), (hx - r * 10, hy - 124), (hx - r * 70, hy - 100),
                    (hx - r * 104, hy - 40), (hx - r * 100, hy + 20), (hx - r * 80, hy - 20), (hx - r * 40, hy - 62),
                    (hx + r * 20, hy - 70)], hf, K, 6)
    fx = hx + r * 26
    nb, hb, augen, ruhe_mund = MIMIK[z.get("mimik", "neutral")]
    if z.get("blinzeln") and augen != "gross":
        augen = "zu"
    for i, dx in enumerate((-34, 36)):
        ex, ey = fx + dx, hy - 14
        rx = 19 if (dx * r) < 0 else 22
        if augen == "zu":
            bogen(d, k, ex, ey + 4, rx, 12, 200, 340, 5)
        else:
            ry = 30 if augen == "gross" else 26
            ell(d, k, ex, ey, rx, ry, (255, 255, 255), K, 4)
            ell(d, k, ex + r * 6, ey + 4, 6, 8, K, None)
            if augen == "halb":
                poly(d, k, [(ex - rx - 3, ey - ry - 3), (ex + rx + 3, ey - ry - 3), (ex + rx + 3, ey - 4),
                            (ex - rx - 3, ey - 4)], f["haut"], None)
                linie(d, k, [(ex - rx, ey - 4), (ex + rx, ey - 4)], 5)
        innen = 1 if i == 0 else -1                     # Brauen: innen tiefer = böse
        y0 = ey - 44 - hb
        linie(d, k, [(ex - 20, y0 - innen * nb * 0.5), (ex + 20, y0 + innen * nb * 0.5)], 7)
        if z.get("mimik") == "weinen":
            poly(d, k, [(ex - 9, ey + 22), (ex + 9, ey + 22), (ex + 11, ey + 96), (ex - 11, ey + 96)], (120, 190, 255),
                 (70, 130, 210), 2)
    mx, my = fx + r * 2, hy + 50
    mund = z.get("mund") or ruhe_mund
    rot = (150, 40, 50)
    if mund == "neutral":
        linie(d, k, [(mx - 16, my), (mx + 16, my)], 5)
    elif mund == "laecheln":
        bogen(d, k, mx, my - 10, 26, 16, 20, 160, 5)
    elif mund == "frown":
        bogen(d, k, mx, my + 12, 24, 14, 200, 340, 5)
    elif mund == "schief":
        linie(d, k, [(mx - 18, my + 4), (mx + 18, my - 6)], 5)
    elif mund == "o":
        ell(d, k, mx, my + 2, 12, 16, rot, K, 4)
    elif mund == "auf":
        ell(d, k, mx, my + 4, 24, 22, rot, K, 4)
        poly(d, k, [(mx - 16, my - 12), (mx + 16, my - 12), (mx + 14, my - 4), (mx - 14, my - 4)], (255, 255, 255), None)
        ell(d, k, mx, my + 16, 12, 7, (236, 110, 120), None)
    elif mund == "breit":
        poly(d, k, [(mx - 32, my - 10), (mx + 32, my - 10), (mx + 20, my + 20), (mx, my + 26), (mx - 20, my + 20)],
             rot, K, 4)
        poly(d, k, [(mx - 26, my - 8), (mx + 26, my - 8), (mx + 23, my), (mx - 23, my)], (255, 255, 255), None)
    elif mund == "zaehne":
        poly(d, k, [(mx - 28, my - 10), (mx + 28, my - 10), (mx + 26, my + 12), (mx - 26, my + 12)], (255, 255, 255), K, 4)
        linie(d, k, [(mx - 26, my + 1), (mx + 26, my + 1)], 3)


def mische(a, b, t):
    t = max(0.0, min(1.0, t))
    t = t * t * (3 - 2 * t)
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def pose_zeit(liste, rel, takt=0.7):
    """Weicher Wechsel durch die Haltungen einer Zeile."""
    if rel < 0:
        rel = 0
    i = int(rel / takt)
    a = POSEN[liste[(i - 1) % len(liste)] if i > 0 else liste[0]]
    b = POSEN[liste[i % len(liste)]]
    t = (rel - i * takt) / 0.2
    name = liste[i % len(liste)]
    return mische(a[0] + a[1], b[0] + b[1], t), name in ("geste", "beide", "abwehr", "jubel", "hoch")


def mund_form(zl, rel, k):
    if not (0 <= rel < len(zl["ton"]) / SR):
        return None
    i = int(rel * SR)
    rms = float(np.sqrt(np.mean(zl["ton"][i:i + SR // FPS] ** 2) + 1e-9))
    if rms < 0.025:
        return None
    return ("auf", "o", "breit", "auf", "zaehne", "o")[random.Random(int(rel * 9) + len(zl["text"])).randrange(6)] \
        if rms < 0.12 else ("auf", "breit")[int(rel * 9) % 2]


def bauen(cfg):
    zeilen, t = [], 0.6
    for z in cfg["dialog"]:
        tv.STIMME = cfg["figuren"][z["wer"]]["stimme"]
        ton, _w, zeiten, _q = tv.sprich_abschnitt(z["sprich"], sd.CACHE)
        t += z.get("vor", 0.12)
        zeilen.append(dict(z=z, ton=ton, zeiten=zeiten, text=z.get("text") or tv.anzeige_text(z["sprich"]), start=t,
                           ende=t + len(ton) / SR))
        t += len(ton) / SR + z.get("nach", 0.0)
    return zeilen, t + cfg.get("ausklang", 1.0)


def frame(cfg, zeilen, zeit, kf, blinz):
    akt = zeilen[0]
    for zl in zeilen:
        if zeit >= zl["start"] - 0.12:
            akt = zl
    z = akt["z"]
    rel = zeit - akt["start"]
    dauer = akt["ende"] - akt["start"]
    wer = z["wer"]
    links, rechts = cfg["links"], z.get("rechts", cfg["rechts"])
    partner = rechts if wer == links else links
    nach = rel - dauer                                        # Zeit seit Satzende
    # Zustände
    zust = {}
    for name in (links, rechts):
        if name is None:
            continue
        spricht = name == wer
        r = 1 if name == links else -1
        liste = z.get("p", ["geste", "ruhe"]) if spricht else z.get("hp", ["ruhe"])
        pose, offen = pose_zeit(liste, rel if spricht else rel * 0.5, 0.7 if spricht else 2.2)
        nick = 0.0
        if spricht and 0 <= rel < dauer:
            i = int(rel * SR)
            nick = min(1.0, float(np.sqrt(np.mean(akt["ton"][i:i + SR // FPS] ** 2) + 1e-9)) * 6)
        zust[name] = dict(x=-SITZ_X if name == links else SITZ_X, r=r, pose=pose, offen=offen,
                          mimik=z.get("m", "neutral") if spricht else z.get("hm", "neutral"),
                          mund=mund_form(akt, rel, kf) if spricht else None,
                          blinzeln=(kf + (7 if spricht else 0)) in blinz, nick=nick)
    einst = z.get("einst", "nah")
    ziel = wer
    if einst == "nah" and dauer > 3.4 and 0.48 * dauer <= rel <= 0.48 * dauer + 0.85 and partner in zust:
        ziel = partner                                        # kurzes Reaktionsbild des Zuhörers
    if z.get("steht") and wer in zust:                        # Sprecher steht auf (Totale)
        zust[wer]["steh"] = min(1.0, max(0.0, rel / 0.35))
        einst = "weit"
    if z.get("abgang") and wer in zust:                       # nach dem Satz aufstehen und zur Tür hinausgehen
        if nach > 0.15:
            einst = "tuer"
            t1 = nach - 0.15
            zust[wer]["steh"] = min(1.0, t1 / 0.35)
            if t1 > 0.35:
                zust[wer]["r"] = 1
                zust[wer]["gang"] = t1
                zust[wer]["x"] = SITZ_X + (t1 - 0.35) * 300
                zust[wer]["pose"] = POSEN["ruhe"][0] + POSEN["ruhe"][1]
                zust[wer]["mimik"] = "selig"
                if zust[wer]["x"] > 800:                          # durch die Tür verschwunden
                    del zust[wer]
    if z.get("eintritt"):                                     # neue Figur kommt vor dem Satz herein und setzt sich
        name = z["eintritt"]
        vor = z.get("vor", 0.12)
        t1 = rel + vor                                        # 0 … vor
        if t1 < vor - 0.05:
            einst = "tuer"
            weg = max(0.0, 1 - t1 / max(0.1, vor - 0.5))
            zust[name]["x"] = SITZ_X + weg * 470
            zust[name]["steh"] = 1.0 if weg > 0 else max(0.0, 1 - (t1 - (vor - 0.5)) / 0.35)
            zust[name]["gang"] = t1 if weg > 0 else None
            zust[name]["r"] = -1
    if einst == "tuer":                                       # Totale mit Tür: Rausgehen und Reinkommen
        k = Kamera(0.95, 210, -470, 1060)
    elif einst == "weit":
        k = Kamera(1.36, 0, -470, 1050)
    else:
        r = 1 if ziel == links else -1
        k = Kamera(1.95 + 0.04 * math.sin(kf * 0.02), (-SITZ_X if ziel == links else SITZ_X) + r * 118, -520, 905)
    img = Image.new("RGB", (W * SS, H * SS), (247, 243, 232))
    d = ImageDraw.Draw(img)
    raum(d, k)
    for name in (links, rechts):
        if name in zust and zust[name].get("steh", 0) < 1:
            stuhl(d, k, -SITZ_X if name == links else SITZ_X, 1 if name == links else -1)
    if rechts is None or rechts not in zust or zust[rechts].get("steh", 0) >= 1:
        stuhl(d, k, SITZ_X, -1)
    for name in (links, rechts):
        if name in zust:
            figur(d, k, cfg["figuren"][name]["aussehen_t"], zust[name])
    tisch(d, k)
    img = img.resize((W, H), Image.LANCZOS)
    fc.text_oben(img, cfg["hook"], y=210)
    sd.untertitel(img, sd.haeppchen(akt, rel))
    img = img.convert("RGBA")
    x0, y0 = rd.LOGO_XY
    ImageDraw.Draw(img).rounded_rectangle([x0 - 18, y0 - 14, x0 + rd.LOGO_BREITE + 18, y0 + 76], radius=16,
                                          fill=(*NAVY, 255))
    rd.logo_marke(img)
    return img.convert("RGB")


class _SK:
    def __init__(self, cfg):
        self.cfg = cfg


def main(pfad, ziel):
    cfg = json.load(open(pfad, encoding="utf-8"))
    for f in cfg["figuren"].values():
        a = f["aussehen"]
        f["aussehen_t"] = {k_: tuple(v) if isinstance(v, list) else v for k_, v in a.items()}
    sd.HELL = True
    zeilen, ende_dialog = bauen(cfg)
    gesamt = ende_dialog + cfg.get("abspann_dauer", 3.0)
    r = random.Random(5)
    blinz = set()
    for kk in range(int(gesamt * FPS) + 20):
        if r.random() < 0.012:
            blinz.update(range(kk, kk + 4))
    sk = _SK(cfg)
    wav = os.path.join(tempfile.mkdtemp(), "t.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((sd.tonspur(sk, zeilen, gesamt) * 32767).astype(np.int16).tobytes())
    os.makedirs(os.path.dirname(ziel), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a", "-shortest",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                          "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-ac", "2",
                          "-movflags", "+faststart", ziel], stdin=subprocess.PIPE)
    for kk in range(int(gesamt * FPS)):
        zeit = kk / FPS
        f = frame(cfg, zeilen, zeit, kk, blinz) if zeit < ende_dialog else sd.abspann(sk, zeit - ende_dialog)
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg-Fehler")
    print(ziel, round(gesamt, 1), "s")
    import vollstaendig
    vollstaendig.pruefe(ziel, [zl["text"] for zl in zeilen], streng=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else
         os.path.join(HIER, "vorschau", "sketche", os.path.basename(sys.argv[1]).replace(".json", ".mp4")))
