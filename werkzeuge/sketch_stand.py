#!/usr/bin/env python3
"""Steh-Sketch im Stil dicker Kontur-Cartoons (Analyse eines Vorbild-Reels, 04.12.2026):
jede Figur steht einzeln im Bild vor einem Büro-Hintergrund, sehr großer runder Kopf mit dicker schwarzer Kontur,
weiße Kulleraugen mit kleinen Pupillen, kurze dicke Brauen, kleiner Zahn-Mund, Kasten-Oberkörper, dünne Arme
mit schwarzen Händen. Schnitt bei jedem Sprecherwechsel, Armhaltung und Mimik wechseln je Satz.
Stimmen, Ton, Untertitel und Abspann aus werkzeuge/sketch_dialog.py.
Aufruf: python werkzeuge/sketch_stand.py <sketch.json> [ziel.mp4]"""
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
import reel_design as rd  # noqa: E402
import sketch_dialog as sd  # noqa: E402
import sketch_szene as sz  # noqa: E402
from bild import NAVY, font, wrap  # noqa: E402

W, H, FPS, SR, SS = 1080, 1920, 30, 48000, 2
K = (16, 16, 18)
CX, CY, R = 540, 900, 232                  # Kopfmitte und -radius
# Armhaltungen: je Arm (Oberarm, Unterarm); 0 = hängt, 90 = waagerecht nach außen, negativ = nach innen
POSEN = {
    "ruhe": ((6, -6), (6, -6)),
    "schulter": ((22, 118), (22, 118)),
    "brust": ((10, -128), (6, -6)),
    "kopf": ((24, 176), (6, -6)),
    "zeigen": ((40, 96), (6, -6)),
    "eine": ((22, 118), (6, -6)),
    "huefte": ((36, -40), (36, -40)),
}
MIMIK = {   # Brauen-Neigung (positiv = böse), Brauen-Höhe, Lider (0..1), Mund in Ruhe
    "neutral": (0, 0, 0, "zu"), "ernst": (10, -4, 0, "frown"), "wut": (18, -8, 0, "frown"),
    "froh": (-4, 6, 0, "laecheln"), "grinsen": (6, 0, 0, "grinsen"), "staunen": (-6, 16, 0, "o"),
    "genervt": (4, -6, 0.45, "zu"), "traurig": (-14, 2, 0, "frown"), "skeptisch": (12, 0, 0.3, "schief"),
}


def P(x, y):
    return x * SS, y * SS


def linie(d, pts, b, f=K):
    q = [P(*a) for a in pts]
    d.line(q, fill=f, width=int(b * SS), joint="curve")
    r = b * SS / 2
    for x, y in q:
        d.ellipse([x - r, y - r, x + r, y + r], fill=f)


def poly(d, pts, f, rand=K, b=10):
    q = [P(*a) for a in pts]
    d.polygon(q, fill=f)
    if rand:
        d.line(q + [q[0]], fill=rand, width=int(b * SS), joint="curve")


def ell(d, cx, cy, rx, ry, f, rand=K, b=10):
    d.ellipse([*P(cx - rx, cy - ry), *P(cx + rx, cy + ry)], fill=f, outline=rand, width=int(b * SS) if rand else 0)


def bogen(d, cx, cy, rx, ry, a0, a1, b=9, f=K):
    linie(d, [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / 14)),
               cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / 14))) for i in range(15)], b, f)


def arm(d, sx, sy, s, wo, wu, offen):
    lo, lu = 176, 160
    ex, ey = sx + s * lo * math.sin(math.radians(wo)), sy + lo * math.cos(math.radians(wo))
    hx, hy = ex + s * lu * math.sin(math.radians(wu)), ey + lu * math.cos(math.radians(wu))
    linie(d, [(sx, sy), (ex, ey), (hx, hy)], 13)
    ell(d, hx, hy, 24, 26, K, None)
    if offen:
        for a in (-40, -12, 16, 44):
            w = math.radians(wu + a)
            linie(d, [(hx, hy), (hx + s * 40 * math.sin(w), hy + 40 * math.cos(w))], 10)


def figur(d, f, z):
    r = z["r"]                                   # Blickrichtung: +1 nach rechts
    by = z.get("by", 0)
    cy = CY + by
    # Beine
    for sx in (-1, 1):
        linie(d, [(CX + sx * 62, 1520), (CX + sx * 62, 1772), (CX + sx * 62 + r * 18, 1778)], 13)
    # Oberkörper
    t0, t1, bw = 1070 + by * 0.5, 1540, 172
    d.rounded_rectangle([*P(CX - bw, t0), *P(CX + bw, t1)], radius=40 * SS, fill=f["farbe"], outline=K, width=12 * SS)
    if f.get("weste"):
        poly(d, [(CX - 46, t0 + 6), (CX + 46, t0 + 6), (CX + 14, t1 - 110), (CX - 14, t1 - 110)], (236, 236, 236), None)
        poly(d, [(CX - 18, t0 + 40), (CX + 18, t0 + 40), (CX + 24, t1 - 150), (CX, t1 - 96), (CX - 24, t1 - 150)],
             f["weste"], K, 6)
    wo1, wu1, wo2, wu2 = z["pose"]
    # vorderer Arm = Seite der Blickrichtung
    arm(d, CX - r * (bw - 4), t0 + 70, -r, wo2, wu2, z.get("offen2", False))
    arm(d, CX + r * (bw - 4), t0 + 70, r, wo1, wu1, z.get("offen", False))
    # Kopf
    if f.get("dutt"):                                       # Haarknoten oben
        ell(d, CX - r * 40, cy - R - 30, 74, 66, f.get("haar", (120, 100, 90)), K, 12)
    if f.get("haar"):                                   # Haarkappe: brauner Kopf, Gesicht als helle Fläche darin
        hf = f["haar"]
        ell(d, CX, cy, R, R, hf, None)
        for a_, l in (() if f.get("dutt") else ((286, 46), (300, 62), (314, 44))):                      # Strähnen oben
            w = math.radians(a_ if r > 0 else 540 - a_)
            poly(d, [(CX + (R - 24) * math.cos(w - 0.08), cy + (R - 24) * math.sin(w - 0.08)),
                     (CX + (R + l) * math.cos(w + r * 0.06), cy + (R + l) * math.sin(w + r * 0.06)),
                     (CX + (R - 24) * math.cos(w + 0.10), cy + (R - 24) * math.sin(w + 0.10))], hf, K, 8)
        ell(d, CX, cy, R - 4, R - 4, hf, None)
        d.chord([*P(CX - R + 6, cy - R + 6), *P(CX + R - 6, cy + R - 6)], 8, 172, fill=f["haut"])
        ell(d, CX + r * 14, cy + R * 0.20, R * 0.90, R * 0.74, f["haut"], None)
        d.ellipse([*P(CX - R, cy - R), *P(CX + R, cy + R)], outline=K, width=14 * SS)
    else:
        ell(d, CX, cy, R, R, f["haut"], K, 14)
    nb, hb, lid, ruhe_mund = MIMIK[z.get("mimik", "neutral")]
    if z.get("blinzeln"):
        lid = 1.0
    fx = CX + r * 26
    for i, dx in enumerate((-96, 98)):
        ex, ey, er = fx + dx * 1.06, cy - 10, 72
        if lid >= 1:
            linie(d, [(ex - er, ey + 6), (ex + er, ey + 6)], 9)
        else:
            ell(d, ex, ey, er, er, (255, 255, 255), K, 9)
            ell(d, ex + r * 26 + z.get("blick", 0) * 14, ey + 8, 10, 12, K, None)
            if lid > 0:
                h = er * 2 * lid
                d.chord([*P(ex - er + 4, ey - er + 4), *P(ex + er - 4, ey + er - 4)], 180 + 90 - math.degrees(
                    math.acos(max(-1, min(1, 1 - 2 * lid)))), 270 + math.degrees(math.acos(max(-1, min(1, 1 - 2 * lid)))),
                    fill=f["haut"])
                linie(d, [(ex - er * 0.86, ey - er + h), (ex + er * 0.86, ey - er + h)], 8)
        innen = 1 if i == 0 else -1
        y0 = ey - er - 34 - hb
        linie(d, [(ex - 44, y0 - innen * nb), (ex + 44, y0 + innen * nb)], 15)
    mx, my = fx + r * 8, cy + 140
    mund = z.get("mund") or ruhe_mund
    weiss = (255, 255, 255)
    if mund == "zu":
        linie(d, [(mx - 26, my), (mx + 26, my)], 9)
    elif mund == "frown":
        bogen(d, mx, my + 20, 34, 22, 205, 335)
    elif mund == "laecheln":
        bogen(d, mx, my - 18, 40, 24, 25, 155)
    elif mund == "schief":
        linie(d, [(mx - 30, my + 8), (mx, my + 2), (mx + 30, my - 12)], 9)
    elif mund == "o":
        ell(d, mx, my + 4, 20, 26, (60, 20, 26), K, 8)
    elif mund == "grinsen":
        poly(d, [(mx - 62, my - 18), (mx + 62, my - 24), (mx + 50, my + 22), (mx - 46, my + 26)], weiss, K, 8)
        linie(d, [(mx - 52, my + 2), (mx + 54, my - 2)], 5)
    elif mund == "auf":                                   # offener Mund mit Zähnen
        poly(d, [(mx - 46, my - 20), (mx + 46, my - 24), (mx + 50, my + 20), (mx - 44, my + 24)], (60, 20, 26), K, 8)
        poly(d, [(mx - 40, my - 16), (mx + 40, my - 20), (mx + 42, my - 2), (mx - 40, my + 2)], weiss, None)
    elif mund == "zaehne":                                # Zähne zusammen, Zickzack
        poly(d, [(mx - 54, my - 16), (mx + 54, my - 20), (mx + 50, my + 20), (mx - 50, my + 22)], weiss, K, 8)
        linie(d, [(mx - 44, my + 4), (mx - 22, my - 4), (mx, my + 4), (mx + 22, my - 4), (mx + 44, my + 2)], 5)
    elif mund == "klein":
        poly(d, [(mx - 30, my - 12), (mx + 30, my - 14), (mx + 26, my + 14), (mx - 26, my + 14)], weiss, K, 8)


_BG = {}


def hintergrund(pfad, zoom, dx):
    key = (pfad, round(zoom, 3), int(dx))
    if key not in _BG:
        if len(_BG) > 80:
            _BG.clear()
        im = Image.open(os.path.join(HIER, pfad)).convert("RGB")
        im = im.crop((0, int(im.height * (0.0 if "szene_" in pfad else 0.03)), im.width, im.height)).resize((int(W * zoom), int(H * zoom)), Image.LANCZOS)
        x0 = (im.width - W) // 2 + int(dx)
        y0 = (im.height - H) // 2
        _BG[key] = im.crop((x0, y0, x0 + W, y0 + H))
    return _BG[key].copy()


def hook(img, text):
    d = ImageDraw.Draw(img)
    f = font("t700", 58)
    zeilen = wrap(d, text, f, 980)
    y = 360
    for i, z in enumerate(zeilen):
        tw = d.textlength(z, font=f)
        d.rounded_rectangle([W / 2 - tw / 2 - 22, y + i * 74 - 8, W / 2 + tw / 2 + 22, y + i * 74 + 62], radius=12,
                            fill=(255, 255, 255))
    for i, z in enumerate(zeilen):
        d.text((W / 2, y + i * 74 + 26), z, font=f, fill=(20, 20, 24), anchor="mm")


def frame(cfg, zeilen, zeit, kf, blinz):
    akt = zeilen[0]
    for zl in zeilen:
        if zeit >= zl["start"] - 0.1:
            akt = zl
    z = akt["z"]
    rel = zeit - akt["start"]
    wer = z["wer"]
    fig = cfg["figuren"][wer]
    nah = 1.22 if z.get("nah") else 1.0
    img = hintergrund(fig["hintergrund"], 1.0 if fig.get("vordergrund") else 1.06 + 0.02 * min(1.0, max(0.0, rel) / 4), 0)
    pose, art = sz.pose_zeit(z.get("p", ["ruhe"]), rel, z.get("takt", 1.1)) if False else (None, None)
    liste = z.get("p", ["ruhe"])
    takt = z.get("takt", 1.2)
    i = int(max(0, rel) / takt)
    a = POSEN[liste[(i - 1) % len(liste)] if i > 0 else liste[0]]
    b = POSEN[liste[i % len(liste)]]
    t = (max(0, rel) - i * takt) / 0.18
    pose = sz.mische(a[0] + a[1], b[0] + b[1], t)
    name = liste[i % len(liste)]
    wipp = 0.0
    if 0 <= rel < len(akt["ton"]) / SR:
        j = int(rel * SR)
        wipp = min(1.0, float(np.sqrt(np.mean(akt["ton"][j:j + SR // FPS] ** 2) + 1e-9)) * 6)
    mund = None
    m = sz.mund_form(akt, rel, kf)
    if m:
        mund = {"auf": "auf", "o": "klein", "breit": "auf", "zaehne": "zaehne"}[m]
    zust = dict(r=fig.get("blick", 1), pose=pose, offen=name in ("schulter", "eine", "zeigen"),
                offen2=name == "schulter", mimik=z.get("m", "neutral"), mund=mund, blinzeln=kf in blinz,
                by=-6 * wipp)
    ebene = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    figur(ImageDraw.Draw(ebene), fig["aussehen_t"], zust)
    ebene = ebene.resize((W, H), Image.LANCZOS)
    img = img.convert("RGBA")
    img.alpha_composite(ebene)
    if fig.get("vordergrund"):                              # z. B. Tresen vor der Figur
        if fig["vordergrund"] not in _BG:
            _BG[fig["vordergrund"]] = Image.open(os.path.join(HIER, fig["vordergrund"])).convert("RGBA")
        img.alpha_composite(_BG[fig["vordergrund"]])
    img = img.convert("RGB")
    if nah > 1:
        cw, ch = int(W / nah), int(H / nah)
        x0, y0 = (W - cw) // 2, int(CY + 120 - ch / 2)
        img = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
    hook(img, cfg["hook"])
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
        f["aussehen_t"] = {k_: tuple(v) if isinstance(v, list) else v for k_, v in f["aussehen"].items()}
    sd.HELL = True
    sd.SUB_Y = 1330
    zeilen, ende_dialog = sz.bauen(cfg)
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
