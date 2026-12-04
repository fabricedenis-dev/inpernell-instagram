#!/usr/bin/env python3
"""Sketch ohne Dialog: „Die Kaffeemaschine im Büro klingt, wie ich mich bei der Arbeit fühle“ (nachgestellt nach
einer Vorlage, eigene Zeichnung). Figur drückt den Knopf, die Maschine kommt groß ins Bild, hat ein Gesicht und
ächzt beim Kaffee-Ausspucken; am Ende starrt die Figur sie an. Ächzen: Bibliotheksstimme, Pumpe: erzeugt.
Aufruf: python werkzeuge/sketch_kaffee.py [ziel.mp4]"""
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
import sketch_stand as st  # noqa: E402
import topjob_video as tv  # noqa: E402
from bild import NAVY, font, wrap  # noqa: E402

W, H, FPS, SR, SS = 1080, 1920, 30, 48000, 2
K = (16, 16, 18)
ZIEL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HIER, "vorschau", "sketche", "sketch_kaffee.mp4")
HOOK = "Wenn die Kaffeemaschine im Büro genau so klingt, wie du dich bei der Arbeit fühlst"
STIMME = "gGjaVIGkCSfKUIBYtNT2"      # Marc (Bibliothek)
AECHZEN = ["[groans loudly, exhausted] Uuuuuuuuugh.", "[strained, pushing] Nnnnnngh! Hnnnngh!",
           "[tired long sigh] Haaaaaaah.", "[groans in pain] Oooooouuuh. Uuuugh.", "[whimpers] Mmmmmmh. Nnnngh.",
           "[relieved exhale] Pfffffff. Haaah."]
FIGUR = {"haut": (232, 220, 190), "haar": (222, 48, 48), "farbe": (232, 220, 190)}
T_DRUCK, T_NAH = 2.6, 3.4            # Knopfdruck, Schnitt auf die Maschine


def P(x, y):
    return x * SS, y * SS


def maschine(d, cx, fuss, s, auf=0.0, strahl=0.0, fuell=0.0, zittern=0.0, gesicht=True, augen_auf=False):
    """Kaffeemaschine; cx = Mitte, fuss = Standlinie, s = Maßstab. auf = Mundöffnung 0..1."""
    def r(x0, y0, x1, y1, f, rad=0, b=8):
        d.rounded_rectangle([*P(cx + x0 * s + zittern, fuss + y0 * s), *P(cx + x1 * s + zittern, fuss + y1 * s)],
                            radius=int(rad * s * SS), fill=f, outline=K, width=max(2, int(b * s * SS)))
    grau, dunkel = (98, 98, 104), (62, 62, 68)
    r(40, -560, 250, -60, (170, 214, 238), 10)                 # Wassertank
    r(-250, -90, 250, 0, dunkel, 30)                           # Sockel
    r(-20, -600, 250, -60, grau, 12)                           # Rücken
    r(-250, -640, 250, -400, grau, 40)                         # Kopf
    r(-270, -700, 230, -620, dunkel, 30)                       # Deckel
    r(-240, -672, 200, -648, (150, 150, 156), 10, 4)
    x0, y0 = cx + zittern, fuss
    if gesicht:
        ey = y0 - 540 * s
        for sx in (-1, 1):
            ex = x0 + (-110 + sx * 70) * s
            if augen_auf:
                d.ellipse([*P(ex - 22 * s, ey - 26 * s), *P(ex + 22 * s, ey + 26 * s)], fill=(255, 255, 255), outline=K,
                          width=int(6 * s * SS))
                d.ellipse([*P(ex - 7 * s, ey - 2 * s), *P(ex + 7 * s, ey + 14 * s)], fill=K)
            else:                                              # zugekniffen: > <
                d.line([P(ex - sx * 26 * s, ey - 20 * s), P(ex + sx * 14 * s, ey), P(ex - sx * 26 * s, ey + 20 * s)],
                       fill=K, width=int(9 * s * SS), joint="curve")
            d.line([P(ex - 34 * s, ey - 52 * s - sx * 10 * s), P(ex + 34 * s, ey - 52 * s + sx * 10 * s)], fill=K,
                   width=int(10 * s * SS))
        mx, my = x0 - 110 * s, y0 - 450 * s
        hoehe = (8 + 46 * auf) * s
        d.ellipse([*P(mx - 46 * s, my - hoehe), *P(mx + 46 * s, my + hoehe)], fill=(70, 20, 26), outline=K,
                  width=int(7 * s * SS))
        if auf > 0.35:
            d.ellipse([*P(mx - 24 * s, my + hoehe * 0.1), *P(mx + 24 * s, my + hoehe * 0.8)], fill=(226, 104, 120))
    # Becher und Strahl
    bx = x0 - 110 * s
    if strahl > 0:
        d.rectangle([*P(bx - 9 * s * strahl, y0 - 400 * s), *P(bx + 9 * s * strahl, y0 - 110 * s)], fill=(94, 54, 30))
    d.polygon([P(bx - 78 * s, y0 - 300 * s), P(bx + 78 * s, y0 - 300 * s), P(bx + 62 * s, y0 - 96 * s),
               P(bx - 62 * s, y0 - 96 * s)], fill=(250, 248, 240), outline=K)
    d.line([P(bx - 78 * s, y0 - 300 * s), P(bx + 78 * s, y0 - 300 * s), P(bx + 62 * s, y0 - 96 * s),
            P(bx - 62 * s, y0 - 96 * s), P(bx - 78 * s, y0 - 300 * s)], fill=K, width=int(8 * s * SS), joint="curve")
    if fuell > 0:
        d.ellipse([*P(bx - 66 * s, y0 - 300 * s - 10 * s), *P(bx + 66 * s, y0 - 300 * s + 14 * s)],
                  fill=(94, 54, 30) if fuell > 0.5 else (250, 248, 240), outline=K, width=int(5 * s * SS))


def raum(d, theke_y, nah):
    d.rectangle([0, 0, W * SS, H * SS], fill=(240, 232, 214))
    if not nah:
        d.rectangle([*P(0, theke_y + 330), *P(W, H)], fill=(238, 200, 188))
        d.line([P(0, theke_y + 330), P(W, theke_y + 330)], fill=K, width=6 * SS)
        d.rectangle([*P(580, theke_y), *P(W + 20, theke_y + 330)], fill=(176, 152, 96), outline=K, width=8 * SS)
        d.rectangle([*P(560, theke_y - 44), *P(W + 20, theke_y)], fill=(248, 220, 120), outline=K, width=8 * SS)
        for bx, by in ((120, 520), (330, 470)):                 # Bilder an der Wand
            d.rectangle([*P(bx, by), *P(bx + 150, by + 190)], fill=(255, 255, 255), outline=K, width=6 * SS)
            d.polygon([P(bx + 16, by + 170), P(bx + 70, by + 70), P(bx + 100, by + 120), P(bx + 134, by + 170)],
                      fill=(150, 190, 160))
    else:
        d.rectangle([*P(-20, theke_y), *P(W + 20, H + 20)], fill=(176, 152, 96), outline=K, width=8 * SS)
        d.rectangle([*P(-20, theke_y - 70), *P(W + 20, theke_y)], fill=(248, 220, 120), outline=K, width=8 * SS)


def hook(img):
    d = ImageDraw.Draw(img)
    f = font("t700", 52)
    zeilen = wrap(d, HOOK, f, 940)
    y = 300
    for i, z in enumerate(zeilen):
        tw = d.textlength(z, font=f)
        d.rounded_rectangle([W / 2 - tw / 2 - 20, y + i * 68 - 8, W / 2 + tw / 2 + 20, y + i * 68 + 58], radius=12,
                            fill=(255, 255, 255))
    for i, z in enumerate(zeilen):
        d.text((W / 2, y + i * 68 + 24), z, font=f, fill=(20, 20, 24), anchor="mm")


def person(img, x, fuss, groesse, zust):
    eb = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    st.figur(ImageDraw.Draw(eb), FIGUR, zust)
    eb = eb.resize((int(W * groesse), int(H * groesse)), Image.LANCZOS)
    # Fußpunkt der Figur liegt bei (540, 1778) im Originalmaß
    img.alpha_composite(eb, (int(x - 540 * groesse), int(fuss - 1778 * groesse)))


def bauen():
    tv.STIMME = STIMME
    teile, t = [], T_NAH + 0.5
    for a in AECHZEN:
        ton = tv.dekodiere(tv.eleven_mp3(a, sd.CACHE))
        laut = np.where(np.abs(ton) > 0.02)[0]
        if len(laut):
            ton = ton[max(0, laut[0] - 2000):laut[-1] + 4000]
        ton = ton * min(6.0, 0.14 / max(1e-6, float(np.sqrt(np.mean(ton[np.abs(ton) > 0.01] ** 2)))))
        teile.append((t, np.clip(ton, -0.98, 0.98).astype(np.float32)))
        t += len(ton) / SR + 0.35
    return teile, t


def huellkurve(teile, n):
    h = np.zeros(n, np.float32)
    for t, ton in teile:
        i = int(t * SR)
        a = np.abs(ton[: max(0, n - i)])
        k = int(0.05 * SR)
        h[i:i + len(a)] = np.convolve(a, np.ones(k) / k, mode="same")
    return h


def main():
    teile, t_ende_nah = bauen()
    t_blick = t_ende_nah + 0.3
    ende = t_blick + 3.4
    gesamt = ende + 3.0
    n = int(gesamt * SR)
    h = huellkurve(teile, n)
    mix = np.zeros(n, np.float32)
    for t, ton in teile:
        i = int(t * SR)
        mix[i:i + len(ton)] += ton[: n - i]
    rng = np.random.default_rng(2)
    from scipy.signal import butter, lfilter
    zeit = np.arange(n) / SR
    pumpe = np.sin(2 * np.pi * 62 * zeit) * 0.5 + np.sin(2 * np.pi * 124 * zeit + np.sin(2 * np.pi * 7 * zeit)) * 0.3
    b_, a_ = butter(2, [900 / (SR / 2), 5000 / (SR / 2)], "band")
    blubb = lfilter(b_, a_, rng.standard_normal(n)) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 13 * zeit)))
    an = ((zeit > T_NAH - 0.6) & (zeit < t_ende_nah)).astype(np.float32)
    k = int(0.2 * SR)
    an = np.convolve(an, np.ones(k) / k, mode="same")
    mix += (pumpe * 0.10 + blubb * 0.06) * an * (0.45 + 4.0 * np.minimum(h, 0.2))
    tk = np.arange(int(0.08 * SR)) / SR
    klick = (np.sin(2 * np.pi * 1400 * tk) * np.exp(-tk * 60) * 0.5).astype(np.float32)
    i = int(T_DRUCK * SR)
    mix[i:i + len(klick)] += klick
    musik = tv.dekodiere(os.path.join(HIER, "assets", "musik", "wallpaper_kevin_macleod.mp3"))
    musik = musik / max(1e-6, float(np.sqrt(np.mean(musik ** 2)))) * 0.2
    musik = np.tile(musik, int(np.ceil(n / len(musik))) + 1)[:n]
    pegel = np.where((zeit > T_NAH - 0.3) & (zeit < t_ende_nah), 0.0, 0.3).astype(np.float32)
    pegel = np.convolve(pegel, np.ones(k) / k, mode="same")
    pegel[-SR:] *= np.linspace(1, 0, SR)
    mix += musik * pegel
    mix = mix / max(1e-6, np.abs(mix).max()) * 0.9
    wav = os.path.join(tempfile.mkdtemp(), "t.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    class SK:
        cfg = {"abspann": ["Kein Bock mehr auf deinen Job?", "Wir finden einen, der zu dir passt.",
                           "Top Jobs aus der Region."]}
    os.makedirs(os.path.dirname(ZIEL), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a", "-shortest",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                          "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-ac", "2",
                          "-movflags", "+faststart", ZIEL], stdin=subprocess.PIPE)
    ruhe = st.POSEN["ruhe"][0] + st.POSEN["ruhe"][1]
    druck = st.POSEN["zeigen"][0] + st.POSEN["ruhe"][1]
    huefte = st.POSEN["huefte"][0] + st.POSEN["huefte"][1]
    fuell = 0.0
    for kf in range(int(gesamt * FPS)):
        t = kf / FPS
        if t >= ende:
            p.stdin.write(sd.abspann(SK, t - ende).tobytes())
            continue
        img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 255))
        d = ImageDraw.Draw(img)
        nah = T_NAH <= t < t_blick
        if nah:
            a = float(h[min(n - 1, int(t * SR))])
            auf = min(1.0, a * 7)
            fuell = min(1.0, fuell + auf / (FPS * 5.5))
            raum(d, 1640, True)
            maschine(d, 600, 1640, 1.55, auf=auf, strahl=auf if auf > 0.25 else 0, fuell=fuell,
                     zittern=random.Random(kf).uniform(-7, 7) * auf)
            img = img.resize((W, H), Image.LANCZOS)
        else:
            raum(d, 1300, False)
            maschine(d, 810, 1256, 0.55, gesicht=t >= t_blick, augen_auf=True, fuell=1.0 if t >= t_blick else 0)
            img = img.resize((W, H), Image.LANCZOS)
            if t < T_NAH:
                f = st.sz.mische(ruhe, druck, (t - 1.6) / 0.5) if t < T_DRUCK + 0.3 else st.sz.mische(druck, ruhe, (t - T_DRUCK - 0.3) / 0.3)
                zust = dict(r=1, pose=f, offen=False, mimik="froh", blinzeln=kf % 70 < 4)
                person(img, 330, 1650, 0.86, zust)
            else:
                tb = t - t_blick                               # starrt die Maschine an, dann in die Kamera
                zust = dict(r=1 if tb < 1.8 else -1, pose=huefte, offen=False,
                            mimik="staunen" if tb < 1.8 else "genervt", blinzeln=0.9 < tb < 1.05 or 2.3 < tb < 2.45,
                            blick=0 if tb < 1.8 else -1)
                person(img, 330, 1650, 0.86, zust)
        img = img.convert("RGB")
        hook(img)
        img = img.convert("RGBA")
        x0, y0 = rd.LOGO_XY
        ImageDraw.Draw(img).rounded_rectangle([x0 - 18, y0 - 14, x0 + rd.LOGO_BREITE + 18, y0 + 76], radius=16,
                                              fill=(*NAVY, 255))
        rd.logo_marke(img)
        p.stdin.write(img.convert("RGB").tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg-Fehler")
    print(ZIEL, round(gesamt, 1), "s")


if __name__ == "__main__":
    main()
