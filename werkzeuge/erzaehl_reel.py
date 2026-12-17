#!/usr/bin/env python3
"""Erzähl-Reel („Du machst … auf. Doch …“): ein Sprecher führt in kurzen Sätzen durch eine Geschichte,
jede Szene ist ein gemaltes Bild (lokale Bild-KI) mit langsamer Kamerafahrt, dazu Infokarten und Marken
(rot = Steuer/Hürde, grün = frei) und ein großes Wort als Untertitel.
Aufruf: python werkzeuge/erzaehl_reel.py <skript.json> [ziel.mp4]
Skript: {"stimme", "musik", "hook" (optional, feste Überschrift oben), "abspann": [..], "szenen": [{"bild": "assets/…png", "fahrt": "rein|raus|links|rechts",
         "zeilen": [{"sprich": "…", "text": "…", "karte": {"titel": "…", "zeilen": ["…"]}, "marke": "…",
                     "farbe": "rot|gruen|gelb"}]}]}"""
import json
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
import sketch_dialog as sd  # noqa: E402
import topjob_video as tv  # noqa: E402
from bild import font, wrap  # noqa: E402

W, H, FPS, SR = 1080, 1920, 30, 48000
K = (16, 16, 18)
FARBEN = {"rot": (214, 52, 52), "gruen": (46, 150, 84), "gelb": (240, 190, 40)}
_BILD = {}


def szenenbild(pfad, fahrt, p):
    """Bild mit langsamer Kamerafahrt; p = 0..1 über die Dauer der Szene."""
    if pfad not in _BILD:
        im = Image.open(os.path.join(HIER, pfad)).convert("RGB")
        im = im.crop((0, int(im.height * 0.03), im.width, im.height))
        _BILD[pfad] = im.resize((int(W * 1.3), int(H * 1.3)), Image.LANCZOS)
    im = _BILD[pfad]
    z0, z1 = {"rein": (1.0, 1.14), "raus": (1.14, 1.0)}.get(fahrt, (1.08, 1.08))
    z = z0 + (z1 - z0) * p
    bw, bh = im.width / (1.3 / 1 * z / 1.0) * 1.0, im.height / (1.3 * z) * 1.0
    bw, bh = W * 1.3 / z, H * 1.3 / z
    dx = {"links": 1 - p, "rechts": p}.get(fahrt, 0.5)
    x0 = (im.width - bw) * dx
    y0 = (im.height - bh) * 0.5
    return im.crop((int(x0), int(y0), int(x0 + bw), int(y0 + bh))).resize((W, H), Image.BILINEAR)


HOOK_Y = [330]   # Oberkante der Infokarten; mit Hook-Zeile weiter unten


def hook(img, text):
    """Feste Überschrift oben (wie bei Meme-Cartoons), unter der Instagram-Kopfzeile, höchstens zwei Zeilen."""
    d = ImageDraw.Draw(img)
    f = font("h800", 54)
    zeilen = wrap(d, text, f, W - 200)[:2]
    h = 40 + len(zeilen) * 66
    d.rounded_rectangle([70, 200, W - 70, 200 + h], radius=24, fill=(255, 255, 255), outline=K, width=6)
    for i, z in enumerate(zeilen):
        d.text((W / 2, 200 + 20 + 33 + i * 66), z, font=f, fill=K, anchor="mm")
    return 200 + h


def karte(img, k, alpha):
    """Weiße Infokarte oben (wie ein Notizzettel), Zeilen mit „!“ am Anfang werden rot."""
    d = ImageDraw.Draw(img)
    ft, fz = font("h800", 46), font("t700", 40)
    zeilen = k.get("zeilen", [])
    h = 96 + len(zeilen) * 58 + (16 if zeilen else 0)
    y = HOOK_Y[0] - int((1 - alpha) * 60)
    d.rounded_rectangle([110, y, W - 110, y + h], radius=22, fill=(255, 255, 255), outline=K, width=5)
    d.text((150, y + 48), k["titel"], font=ft, fill=K, anchor="lm")
    for i, z in enumerate(zeilen):
        rot = z.startswith("!")
        d.text((150, y + 118 + i * 58), z.lstrip("!"), font=fz, fill=FARBEN["rot"] if rot else (50, 50, 56), anchor="lm")


def marke(img, text, farbe, alpha):
    d = ImageDraw.Draw(img)
    f = font("h800", 50)
    tw = d.textlength(text, font=f)
    y = 1040 + int((1 - alpha) * 30)
    d.rounded_rectangle([W / 2 - tw / 2 - 30, y - 44, W / 2 + tw / 2 + 30, y + 44], radius=16, fill=FARBEN[farbe],
                        outline=(255, 255, 255), width=5)
    d.text((W / 2, y), text, font=f, fill=(255, 255, 255) if farbe != "gelb" else K, anchor="mm")


def wort(img, zl, rel):
    w = zl["text"].split()
    n = max(1, len(zl["zeiten"]))
    k = sum(1 for a, _ in zl["zeiten"] if a <= rel + 0.03)
    if k <= 0 or rel > zl["dauer"] + 0.2:
        return
    t = w[min(len(w) - 1, int((k - 1) * len(w) / n))].strip(".,:;!?„“").upper()
    d = ImageDraw.Draw(img)
    gr = 104
    while gr > 56 and d.textlength(t, font=font("h800", gr)) > 960:
        gr -= 4
    d.text((W / 2, 1290), t, font=font("h800", gr), fill=(255, 255, 255), anchor="mm", stroke_width=10, stroke_fill=K)


def main(pfad, ziel):
    cfg = json.load(open(pfad, encoding="utf-8"))
    tv.STIMME = cfg["stimme"]
    zeilen, t = [], 0.3
    for si, sz in enumerate(cfg["szenen"]):
        sz["start"] = t
        for z in sz["zeilen"]:
            ton, _w, zeiten, _q = tv.sprich_abschnitt(z["sprich"], sd.CACHE)
            zeilen.append(dict(z=z, sz=sz, ton=ton, zeiten=zeiten, text=z.get("text") or tv.anzeige_text(z["sprich"]),
                               start=t, dauer=len(ton) / SR))
            t += len(ton) / SR + z.get("nach", 0.12)
        sz["ende"] = t
    ende_text = t + 0.5
    gesamt = ende_text + 3.0
    n = int(gesamt * SR)
    mix = np.zeros(n, np.float32)
    for zl in zeilen:
        i = int(zl["start"] * SR)
        mix[i:i + len(zl["ton"])] += zl["ton"][: n - i] * 0.95
    m = tv.dekodiere(os.path.join(HIER, cfg["musik"]))
    m = m / max(1e-6, float(np.sqrt(np.mean(m ** 2)))) * 0.2
    m = np.tile(m, int(np.ceil(n / len(m))) + 1)[:n]
    pegel = np.full(n, 0.14, np.float32)
    pegel[int(ende_text * SR):] = 0.5
    pegel[-SR:] *= np.linspace(1, 0, SR)
    mix += m * pegel
    mix = mix / max(1e-6, np.abs(mix).max()) * 0.9
    wav = os.path.join(tempfile.mkdtemp(), "t.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    class SK:
        pass
    SK.cfg = cfg
    os.makedirs(os.path.dirname(ziel), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a", "-shortest",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                          "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-ac", "2",
                          "-movflags", "+faststart", ziel], stdin=subprocess.PIPE)
    for kf in range(int(gesamt * FPS)):
        zeit = kf / FPS
        if zeit >= ende_text:
            p.stdin.write(sd.abspann(SK, zeit - ende_text).tobytes())
            continue
        akt = zeilen[0]
        for zl in zeilen:
            if zeit >= zl["start"] - 0.05:
                akt = zl
        sz = akt["sz"]
        img = szenenbild(sz["bild"], sz.get("fahrt", "rein"), min(1.0, max(0.0, (zeit - sz["start"]) /
                                                                         max(0.1, sz["ende"] - sz["start"]))))
        rel = zeit - akt["start"]
        a = min(1.0, max(0.0, rel / 0.2))
        if cfg.get("hook"):
            HOOK_Y[0] = hook(img, cfg["hook"]) + 40
        if akt["z"].get("karte"):
            karte(img, akt["z"]["karte"], a)
        if akt["z"].get("marke"):
            marke(img, akt["z"]["marke"], akt["z"].get("farbe", "rot"), a)
        wort(img, akt, rel)
        img = img.convert("RGBA")
        rd.logo_marke(img)
        p.stdin.write(img.convert("RGB").tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg-Fehler")
    print(ziel, round(gesamt, 1), "s")
    import vollstaendig
    vollstaendig.pruefe(ziel, [zl["text"] for zl in zeilen], streng=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else
         os.path.join(HIER, "vorschau", "sketche", os.path.basename(sys.argv[1]).replace(".json", ".mp4")))
