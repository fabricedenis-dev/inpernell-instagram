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
POSEN = {   # je Arm (Oberarm, Unterarm): 0 = hängt, 90 = waagerecht nach außen, 180 = hoch, negativ = nach innen
    "ruhe": ((24, 62), (20, -34)),
    "verschraenkt": ((46, -96), (46, -96)),
    "geste": ((48, 142), (20, -34)),
    "beide": ((50, 142), (50, 142)),
    "zeigen": ((66, 102), (20, -34)),
    "hoch": ((138, 176), (20, -34)),
    "jubel": ((138, 176), (138, 176)),
    "kopf": ((58, 204), (20, -34)),
    "tisch": ((52, 84), (20, -34)),
    "abwehr": ((62, 152), (62, 152)),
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
    for x in (-180, 180):
        poly(d, k, [(x - 16, -318), (x + 16, -318), (x + 16, 0), (x - 16, 0)], (52, 54, 60), K, 3)
    poly(d, k, [(-222, -330), (222, -330), (222, -306), (-222, -306)], (52, 54, 60), K, 3)
    poly(d, k, [(-200, -372), (200, -372), (246, -330), (-246, -330)], (226, 192, 146), K, 4)
    poly(d, k, [(-120, -362), (-30, -362), (-22, -344), (-128, -344)], (255, 255, 255), K, 3)       # Papier
    linie(d, k, [(-100, -353), (-56, -353)], 4)
    poly(d, k, [(40, -362), (130, -362), (140, -344), (34, -344)], (52, 54, 62), K, 3)             # Mappe


def stuhl(d, k, x, r):
    """Gepolsterter Stuhl mit Rohrgestell; r = Seite, zu der die Figur sitzt (+1 = Tisch rechts)."""
    rohr = (176, 176, 180)
    linie(d, k, [(x - r * 118, -236), (x - r * 128, -8), (x + r * 96, -8), (x + r * 112, -246)], 7, rohr)
    linie(d, k, [(x - r * 70, -236), (x - r * 76, -60), (x + r * 60, -60)], 6, rohr)
    poly(d, k, [(x - r * 156, -560), (x - r * 120, -590), (x - r * 30, -596), (x - r * 6, -570), (x + r * 8, -300),
                (x - r * 128, -268)], (136, 136, 142), K, 4)
    poly(d, k, [(x - r * 146, -292), (x + r * 126, -304), (x + r * 152, -268), (x + r * 140, -238), (x - r * 120, -224),
                (x - r * 150, -250)], (158, 158, 164), K, 4)


def _hand(d, k, hx, hy, s, wu, art):
    """Schwarze Hand mit Fingern; art: offen | faust | zeigen."""
    ux, uy = s * math.sin(math.radians(wu)), math.cos(math.radians(wu))
    ell(d, k, hx + ux * 8, hy + uy * 8, 13, 13, K, None)
    if art == "zeigen":
        linie(d, k, [(hx + ux * 8, hy + uy * 8), (hx + ux * 44, hy + uy * 44)], 7)
    elif art == "offen":
        for a in (-40, -14, 12, 38):
            w = math.radians(wu + a)
            linie(d, k, [(hx + ux * 8, hy + uy * 8), (hx + ux * 8 + s * 28 * math.sin(w), hy + uy * 8 + 28 * math.cos(w))], 6)


def _arm(d, k, sx, sy, s, wo, wu, art):
    lo, lu = 122, 112
    ex = sx + s * lo * math.sin(math.radians(wo))
    ey = sy + lo * math.cos(math.radians(wo))
    hx = ex + s * lu * math.sin(math.radians(wu))
    hy = ey + lu * math.cos(math.radians(wu))
    linie(d, k, [(sx, sy), (ex, ey), (hx, hy)], 6.5)
    _hand(d, k, hx, hy, s, wu, art)


def _haar(d, k, hx, hy, r, farbe, a0=-48, a1=128):
    aussen = []
    n = int((a1 - a0) / 14)
    for i in range(n + 1):
        w = math.radians(a0 + (a1 - a0) * i / n)
        rad = 112 + (10 if i % 2 else 2)
        aussen.append((hx - r * rad * math.sin(w), hy - rad * math.cos(w)))
    innen = []
    for i in range(n + 1):
        w = math.radians(a1 - 12 - (a1 - a0 - 20) * i / n)
        rad = 84 + (8 if i % 2 else -4)
        innen.append((hx - r * rad * math.sin(w), hy - rad * math.cos(w)))
    poly(d, k, aussen + innen, farbe, K, 4)


def figur(d, k, f, z):
    """Strichfigur im Meme-Cartoon-Stil: großer runder Kopf, schwarze ovale Augen, dünne Linien, schmaler Körper."""
    x, r = z["x"], z["r"]
    steh = z.get("steh", 0.0)
    hueft_y = -268 - 132 * steh
    gang = z.get("gang")
    if steh < 1:                                             # sitzt: Oberschenkel zum Tisch, Unterschenkel nach unten
        for off in (0, 26):
            kx = x + r * (150 - off) * (1 - steh) + (r * 8 if off else 0) * steh
            ky = (hueft_y + 22) * (1 - steh) + (-200) * steh
            linie(d, k, [(x + r * off * 0.3, hueft_y), (kx, ky), (kx - r * 8 * (1 - steh), 0),
                         (kx - r * 8 * (1 - steh) + r * 40, 0)], 7.5)
    else:
        for i, ph in enumerate((0, math.pi)):
            sw = 46 * math.sin(gang * 9 + ph) if gang is not None else (12 if i else -12)
            linie(d, k, [(x, hueft_y), (x + sw * 0.5, -200), (x + sw, 0), (x + sw + r * 36, 0)], 7.5)
    nick = z.get("nick", 0)
    sx0, sy0 = x + r * 4 * (1 - steh), hueft_y - 196
    wo1, wu1, wo2, wu2 = z["pose"]
    art = z.get("hand", "faust")
    _arm(d, k, sx0 - r * 20, sy0 + 12, -r, wo2, wu2, "offen" if art == "offen" else "faust")   # Arm auf der abgewandten Seite
    # Körper
    koerper = [(sx0 - 30, sy0), (sx0 + 30, sy0), (x + 46, hueft_y + 10), (x - 46, hueft_y + 10)]
    if f.get("sakko"):
        poly(d, k, koerper, (255, 255, 255), K, 4)
        for sgn in (-1, 1):
            poly(d, k, [(sx0 + sgn * 30, sy0), (sx0 + sgn * 9, sy0), (x + sgn * 14, hueft_y + 10), (x + sgn * 46, hueft_y + 10)],
                 f["farbe"], K, 3)
    else:
        poly(d, k, koerper, f["farbe"], K, 4)
    if f.get("krawatte"):
        poly(d, k, [(sx0 - 8, sy0 + 4), (sx0 + 8, sy0 + 4), (sx0 + 12, sy0 + 96), (sx0, sy0 + 118), (sx0 - 12, sy0 + 96)],
             f["krawatte"], K, 3)
    if f.get("hoodie"):
        for sgn in (-1, 1):
            linie(d, k, [(sx0 + sgn * 8, sy0 + 8), (sx0 + sgn * 9, sy0 + 70)], 3, (245, 245, 245))
    _arm(d, k, sx0 + r * 20, sy0 + 12, r, wo1, wu1, art)                                        # Arm zur Tischseite
    # Hals und Kopf
    hx, hy = sx0 + r * 6, sy0 - 124 + 4 * nick
    linie(d, k, [(sx0, sy0 + 4), (hx, hy + 96)], 6.5)
    hf = f.get("haar_farbe", (62, 46, 30))
    haar = f.get("haar")
    if haar == "lang":
        poly(d, k, [(hx - 112, hy - 40), (hx - 122, hy + 60), (hx - 104, hy + 150), (hx - 60, hy + 170), (hx, hy + 120),
                    (hx + 60, hy + 170), (hx + 104, hy + 150), (hx + 122, hy + 60), (hx + 112, hy - 40)], hf, K, 4)
    ell(d, k, hx, hy, 106, 108, f["haut"], K, 5)
    if haar == "kurz":
        _haar(d, k, hx, hy, r, hf)
    elif haar == "lang":
        _haar(d, k, hx, hy, r, hf, -80, 80)
    fx = hx + r * 14
    nb, hb, augen, ruhe_mund = MIMIK[z.get("mimik", "neutral")]
    if z.get("blinzeln") and augen != "gross":
        augen = "zu"
    for i, dx in enumerate((-30, 32)):
        ex, ey = fx + dx, hy - 20
        if augen == "zu":
            bogen(d, k, ex, ey + 6, 14, 10, 200, 340, 4.5)
        else:
            ry = {"gross": 25, "halb": 12}.get(augen, 21)
            ell(d, k, ex, ey + (8 if augen == "halb" else 0), 9.5 if augen != "gross" else 11, ry, K, None)
            if augen == "halb":
                linie(d, k, [(ex - 16, ey - 8), (ex + 16, ey - 8)], 4.5)
        innen = 1 if i == 0 else -1
        y0 = ey - 44 - hb
        linie(d, k, [(ex - 18, y0 + 6 - innen * nb * 0.6), (ex, y0 - 4), (ex + 18, y0 + 6 + innen * nb * 0.6)], 4.5)
        if z.get("mimik") == "weinen":
            poly(d, k, [(ex - 8, ey + 26), (ex + 8, ey + 26), (ex + 10, ey + 104), (ex - 10, ey + 104)], (130, 196, 255),
                 (70, 130, 210), 2)
    mx, my = fx + r * 2, hy + 54
    mund = z.get("mund") or ruhe_mund
    dunkel, zunge, weiss = (70, 20, 28), (236, 112, 128), (255, 255, 255)
    if mund == "neutral":
        linie(d, k, [(mx - 16, my), (mx + 16, my)], 4.5)
    elif mund == "laecheln":
        bogen(d, k, mx, my - 12, 30, 18, 15, 165, 4.5)
    elif mund == "frown":
        bogen(d, k, mx, my + 14, 24, 14, 200, 340, 4.5)
    elif mund == "schief":
        linie(d, k, [(mx - 20, my + 4), (mx, my + 2), (mx + 20, my - 8)], 4.5)
    elif mund == "o":
        ell(d, k, mx, my + 2, 13, 17, dunkel, K, 4)
    elif mund == "auf":                                      # weit offen: Zähne oben, Zunge unten
        poly(d, k, [(mx - 30, my - 16), (mx + 30, my - 20), (mx + 34, my + 22), (mx + 12, my + 34), (mx - 22, my + 30),
                    (mx - 34, my + 8)], dunkel, K, 4)
        poly(d, k, [(mx - 26, my - 13), (mx + 27, my - 17), (mx + 28, my - 6), (mx - 28, my - 3)], weiss, None)
        ell(d, k, mx + 4, my + 20, 16, 9, zunge, None)
    elif mund == "breit":                                    # lachend offen
        poly(d, k, [(mx - 40, my - 14), (mx + 40, my - 18), (mx + 30, my + 16), (mx + 4, my + 30), (mx - 26, my + 20)],
             dunkel, K, 4)
        poly(d, k, [(mx - 35, my - 11), (mx + 36, my - 15), (mx + 33, my - 4), (mx - 32, my - 1)], weiss, None)
        ell(d, k, mx + 4, my + 16, 18, 9, zunge, None)
    elif mund == "zaehne":
        poly(d, k, [(mx - 30, my - 10), (mx + 30, my - 12), (mx + 28, my + 12), (mx - 28, my + 12)], weiss, K, 4)
        linie(d, k, [(mx - 28, my + 1), (mx + 28, my)], 3)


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
    art = "zeigen" if name == "zeigen" else ("offen" if name in ("geste", "beide", "abwehr", "jubel", "hoch", "tisch") else "faust")
    return mische(a[0] + a[1], b[0] + b[1], t), art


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
        zust[name] = dict(x=-SITZ_X if name == links else SITZ_X, r=r, pose=pose, hand=offen,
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
        k = Kamera(0.98, 210, -470, 1180)
    elif einst == "weit":
        k = Kamera(1.3, 0, -470, 1180)
    else:
        r = 1 if ziel == links else -1
        k = Kamera(1.85 + 0.03 * math.sin(kf * 0.02), (-SITZ_X if ziel == links else SITZ_X) + r * 70, -470, 1050)
    img = Image.new("RGB", (W * SS, H * SS), (247, 243, 232))
    d = ImageDraw.Draw(img)
    raum(d, k)
    for name in (links, rechts):
        if name in zust and zust[name].get("steh", 0) < 1:
            stuhl(d, k, -SITZ_X if name == links else SITZ_X, 1 if name == links else -1)
    if rechts is None or rechts not in zust or zust[rechts].get("steh", 0) >= 1:
        stuhl(d, k, SITZ_X, -1)
    tisch(d, k)
    for name in (links, rechts):
        if name in zust:
            figur(d, k, cfg["figuren"][name]["aussehen_t"], zust[name])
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
