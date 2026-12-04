#!/usr/bin/env python3
"""Format „… erklärt von Pinguinen“: weißer Hintergrund, eigener 3D-Pinguin (lokale Bild-KI) mit ausgeschnittenen
Requisiten, trockener Sprecher in absichtlich einfachem Pinguin-Deutsch, ein großes Wort als Untertitel.
Aufruf: python werkzeuge/pinguin_erklaert.py <skript.json> [ziel.mp4]
Skript: {"titel": [...], "stimme": "...", "musik": "...", "szenen": [{"sprich": "...", "teile": [...]}, ...]}
Teil: {"bild": "pinguin", "x": 540, "y": 1200, "h": 600, "spiegeln": false, "deko": ["krawatte", "helm", "traene"]}
      {"zettel": ["Arbeitsvertrag", "Zeitarbeit"], "x": 760, "y": 820}
      {"pfeil": [x0, y0, x1, y1]} · {"schild": "ZEITARBEIT", "x": .., "y": ..} · {"frage": [x, y]} · {"text": "..", "y": ..}"""
import json
import math
import os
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
import topjob_video as tv  # noqa: E402
from bild import NAVY, NAVY_HELL, ORANGE, font  # noqa: E402

W, H, FPS, SR = 1080, 1920, 30, 48000
CACHE = os.path.join(HIER, "vorschau", "memes", "ton")
BILDER = os.path.join(HIER, "assets", "pinguin")
K = (20, 20, 24)
_SPR = {}


def sprite(name, h, spiegeln=False):
    key = (name, h, spiegeln)
    if key not in _SPR:
        im = Image.open(os.path.join(BILDER, name + ".png")).convert("RGBA")
        box = im.getchannel("A").getbbox()
        im = im.crop(box) if box else im
        im = im.resize((max(1, int(im.width * h / im.height)), h), Image.LANCZOS)
        if spiegeln:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        _SPR[key] = im
    return _SPR[key]


def deko(img, t, x, y, h):
    """Zubehör am Pinguin: x/y = Fußpunkt Mitte, h = Höhe."""
    d = ImageDraw.Draw(img)
    s = h / 600
    for art in t.get("deko", []):
        if art in ("krawatte", "krawatte_grau", "krawatte_rot", "krawatte_schwarz"):
            f = {"krawatte": ORANGE, "krawatte_grau": (120, 120, 130), "krawatte_rot": (200, 30, 40),
                 "krawatte_schwarz": (25, 25, 30)}[art]
            cx, cy = x, y - h * 0.62
            d.polygon([(cx - 16 * s, cy), (cx + 16 * s, cy), (cx + 8 * s, cy + 18 * s), (cx + 22 * s, cy + 120 * s),
                       (cx, cy + 150 * s), (cx - 22 * s, cy + 120 * s), (cx - 8 * s, cy + 18 * s)], fill=f, outline=K)
        elif art == "helm":
            cx, cy = x, y - h * 0.93
            d.chord([cx - 95 * s, cy - 70 * s, cx + 95 * s, cy + 70 * s], 180, 360, fill=(250, 200, 30), outline=K,
                    width=max(2, int(5 * s)))
            d.rectangle([cx - 115 * s, cy - 4 * s, cx + 115 * s, cy + 12 * s], fill=(250, 200, 30), outline=K)
        elif art == "traene":
            cx, cy = x + 46 * s, y - h * 0.78
            d.polygon([(cx, cy), (cx - 14 * s, cy + 30 * s), (cx + 14 * s, cy + 30 * s)], fill=(110, 180, 255))
            d.ellipse([cx - 15 * s, cy + 18 * s, cx + 15 * s, cy + 48 * s], fill=(110, 180, 255), outline=K)
        elif art == "wolke":
            cx, cy = x, y - h * 1.12
            for dx, r in ((-70, 55), (0, 75), (70, 55)):
                d.ellipse([cx + (dx - r) * s, cy - r * s, cx + (dx + r) * s, cy + r * s], fill=(120, 130, 145))
            for dx in (-60, -20, 20, 60):
                d.line([cx + dx * s, cy + 60 * s, cx + (dx - 10) * s, cy + 110 * s], fill=(110, 180, 255),
                       width=max(2, int(6 * s)))
        elif art == "brille":
            cx, cy = x, y - h * 0.80
            d.rounded_rectangle([cx - 95 * s, cy - 22 * s, cx - 8 * s, cy + 28 * s], radius=int(10 * s), fill=K)
            d.rounded_rectangle([cx + 8 * s, cy - 22 * s, cx + 95 * s, cy + 28 * s], radius=int(10 * s), fill=K)
            d.line([cx - 10 * s, cy - 10 * s, cx + 10 * s, cy - 10 * s], fill=K, width=max(2, int(6 * s)))


def zettel(img, zeilen, x, y):
    w, h = 400, 120 + 70 * len(zeilen)
    z = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(z)
    d.rectangle([0, 0, w - 1, h - 1], fill=(255, 255, 255), outline=K, width=4)
    for i in range(len(zeilen) + 1):
        d.line([30, 110 + i * 70, w - 30, 110 + i * 70], fill=(200, 210, 230), width=2)
    for i, t in enumerate(zeilen):
        d.text((34, 40 + i * 70), t, font=font("h800" if i == 0 else "t400", 44 if i == 0 else 40), fill=K)
    z = z.rotate(-4, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(z, (int(x - z.width / 2), int(y - z.height / 2)))


def pfeil(img, x0, y0, x1, y1):
    d = ImageDraw.Draw(img)
    d.line([x0, y0, x1, y1], fill=(230, 40, 40), width=18)
    a = math.atan2(y1 - y0, x1 - x0)
    d.polygon([(x1 + 40 * math.cos(a), y1 + 40 * math.sin(a)),
               (x1 + 40 * math.cos(a + 2.4), y1 + 40 * math.sin(a + 2.4)),
               (x1 + 40 * math.cos(a - 2.4), y1 + 40 * math.sin(a - 2.4))], fill=(230, 40, 40))


def szene_bild(sz, rel, k):
    img = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    for n, t in enumerate(sz["teile"]):
        start = t.get("ab", 0.0)
        if rel < start:
            continue
        p = min(1.0, (rel - start) / 0.22)
        pop = 1 + 0.18 * math.sin(math.pi * p) if p < 1 else 1.0          # kurzes Aufploppen
        if "bild" in t:
            h = int(t.get("h", 600) * pop)
            sp = sprite(t["bild"], h, t.get("spiegeln", False))
            wack = 3 * math.sin(k * 0.18 + n) if t["bild"].startswith("pinguin") else 0
            if t.get("huepfen"):
                wack = 0
            sp2 = sp.rotate(wack, expand=True, resample=Image.BICUBIC) if wack else sp
            hy = -abs(int(40 * math.sin(k * 0.45))) if t.get("huepfen") else 0
            x, y = t.get("x", 540), t.get("y", 1250) + hy
            img.alpha_composite(sp2, (int(x - sp2.width / 2), int(y - sp2.height)))
            deko(img, t, x, y, h)
        elif "zettel" in t:
            zettel(img, t["zettel"], t.get("x", 540), t.get("y", 800))
        elif "gitter" in t:
            d = ImageDraw.Draw(img)
            x0, y0, x1, y1 = t["gitter"]
            for gx in range(x0, x1 + 1, 70):
                d.rectangle([gx - 9, y0, gx + 9, y1], fill=(70, 70, 78), outline=K)
            for gy in (y0, y1):
                d.rectangle([x0 - 20, gy - 12, x1 + 20, gy + 12], fill=(70, 70, 78), outline=K)
        elif "pfeil" in t:
            pfeil(img, *t["pfeil"])
        elif "schild" in t:
            d = ImageDraw.Draw(img)
            f = font("h800", t.get("gr", 46))
            tw = d.textlength(t["schild"], font=f)
            x, y = t["x"], t["y"]
            d.rounded_rectangle([x - tw / 2 - 22, y - 38, x + tw / 2 + 22, y + 38], radius=12,
                                fill=tuple(t.get("farbe", NAVY)), outline=K, width=3)
            d.text((x, y), t["schild"], font=f, fill=(255, 255, 255), anchor="mm")
        elif "frage" in t:
            d = ImageDraw.Draw(img)
            d.text(tuple(t["frage"]), "?", font=font("h800", 160), fill=ORANGE, anchor="mm", stroke_width=6,
                   stroke_fill=K)
        elif "text" in t:
            d = ImageDraw.Draw(img)
            d.text((540, t.get("y", 420)), t["text"], font=font("h800", t.get("gr", 64)), fill=t.get("farbe", K),
                   anchor="mm")
    return img


def titel(img, zeilen):
    d = ImageDraw.Draw(img)
    d.text((540, 420), zeilen[0], font=font("h800", 84), fill=K, anchor="mm")
    d.text((540, 510), zeilen[1], font=font("t400", 48), fill=K, anchor="mm")
    for (x, y, r) in ((150, 380, 26), (930, 400, 30), (190, 520, 18), (890, 530, 20)):
        pts = [(x + (r if i % 2 == 0 else r * 0.45) * math.sin(math.radians(i * 36)),
                y - (r if i % 2 == 0 else r * 0.45) * math.cos(math.radians(i * 36))) for i in range(10)]
        d.polygon(pts, fill=ORANGE)


def wort_untertitel(img, zl, rel):
    w = zl["text"].split()
    n = max(1, len(zl["zeiten"]))
    k = sum(1 for a, _ in zl["zeiten"] if a <= rel + 0.03)
    if k <= 0 or rel > zl["dauer"] + 0.15:
        return
    t = w[min(len(w) - 1, int((k - 1) * len(w) / n))].strip(".,:;!?")
    d = ImageDraw.Draw(img)
    gr = 88
    while gr > 50 and d.textlength(t, font=font("h800", gr)) > 960:
        gr -= 4
    d.text((540, 1330), t, font=font("h800", gr), fill=(255, 255, 255), anchor="mm", stroke_width=9, stroke_fill=K)


def main(pfad, ziel):
    cfg = json.load(open(pfad, encoding="utf-8"))
    tv.STIMME = cfg["stimme"]
    zeilen, t = [], 0.4
    for sz in cfg["szenen"]:
        ton, woerter, zeiten, _q = tv.sprich_abschnitt(sz["sprich"], CACHE)
        zeilen.append(dict(sz=sz, ton=ton, zeiten=zeiten, text=sz.get("text") or tv.anzeige_text(sz["sprich"]),
                           start=t, dauer=len(ton) / SR))
        t += len(ton) / SR + sz.get("nach", 0.18)
    ende_text = t + 0.6
    gesamt = ende_text + 3.0
    n = int(gesamt * SR)
    mix = np.zeros(n, np.float32)
    for zl in zeilen:
        i = int(zl["start"] * SR)
        mix[i:i + len(zl["ton"])] += zl["ton"] * 0.95
    roh = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(HIER, cfg["musik"]), "-f", "s16le", "-ac",
                          "1", "-ar", str(SR), "pipe:1"], capture_output=True, check=True).stdout
    m = np.frombuffer(roh, np.int16).astype(np.float32) / 32768
    m = m / max(1e-6, float(np.sqrt(np.mean(m ** 2)))) * 0.2
    m = np.tile(m, int(np.ceil(n / len(m))) + 1)[:n]
    pegel = np.full(n, 0.12, np.float32)
    pegel[int(ende_text * SR):] = 0.5
    aus = np.ones(n, np.float32)
    aus[-SR:] = np.linspace(1, 0, SR)
    mix += m * pegel * aus
    mix = mix / max(1e-6, np.abs(mix).max()) * 0.9
    wav = os.path.join(tempfile.mkdtemp(), "t.wav")
    with wave.open(wav, "wb") as wv:
        wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(SR)
        wv.writeframes((mix * 32767).astype(np.int16).tobytes())
    abspann = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(abspann)
    for y in range(H):
        tt = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(NAVY_HELL[i] + (NAVY[i] - NAVY_HELL[i]) * tt) for i in range(3)))
    lg = Image.open(os.path.join(HIER, "assets", "logo.png")).convert("RGBA")
    lg = lg.resize((760, round(lg.height * 760 / lg.width)), Image.LANCZOS)
    abspann.paste(lg, ((W - 760) // 2, 640), lg)
    d.text((W // 2, 880), "Direktvermittlung", font=font("h800", 64), fill=ORANGE, anchor="ma")
    for i, z in enumerate(cfg["abspann"]):
        d.text((W // 2, 1060 + i * 66), z, font=font("t400", 48), fill=(255, 255, 255), anchor="ma")
    os.makedirs(os.path.dirname(ziel), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a", "-shortest",
                          "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                          "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-ac", "2",
                          "-movflags", "+faststart", ziel], stdin=subprocess.PIPE)
    for k in range(int(gesamt * FPS)):
        zeit = k / FPS
        if zeit >= ende_text:
            f = abspann
        else:
            akt = zeilen[0]
            for zl in zeilen:
                if zeit >= zl["start"] - 0.1:
                    akt = zl
            rel = zeit - akt["start"]
            img = szene_bild(akt["sz"], rel, k)
            if akt is zeilen[0]:
                titel(img, cfg["titel"])
            wort_untertitel(img, akt, rel)
            x0, y0 = rd.LOGO_XY                       # Logo ist weiß: auf weißem Grund ein Navy-Feld darunter
            ImageDraw.Draw(img).rounded_rectangle([x0 - 18, y0 - 14, x0 + rd.LOGO_BREITE + 18, y0 + 76], radius=16,
                                                  fill=NAVY)
            rd.logo_marke(img)
            f = img.convert("RGB")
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
