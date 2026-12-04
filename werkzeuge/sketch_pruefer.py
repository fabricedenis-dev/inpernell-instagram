#!/usr/bin/env python3
"""Sketch-Prüfer: misst an den fertigen Sprachaufnahmen, ob ein Dialog natürlich klingt, bevor gerendert wird.
Geprüft wird je Zeile und insgesamt: Sprechtempo, Satzlänge, Tonhöhe und Melodie (eintönig?), Lautstärke,
Unterschied der Stimmen, Pausen zwischen den Zeilen, Gesprächswechsel, Gesamtlänge.
Den Witz kann ein Programm nicht messen: dafür gilt die Checkliste in reels/SKETCH_PRUEFUNG.md.
Aufruf: python werkzeuge/sketch_pruefer.py <sketch.json>   (Rückgabewert 3 bei Warnungen)"""
import json
import os
import sys

import numpy as np

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(HIER, "werkzeuge"))
import sketch_dialog as sd  # noqa: E402
import topjob_video as tv  # noqa: E402

SR = 48000


def tonhoehe(ton):
    """Grundfrequenz je 40-ms-Fenster per Autokorrelation (70–380 Hz); nur stimmhafte Fenster."""
    x = ton[::3].astype(np.float64)                     # 16 kHz reicht
    sr = SR // 3
    n, schritt = int(0.04 * sr), int(0.02 * sr)
    lo, hi = sr // 380, sr // 70
    f0 = []
    for i in range(0, len(x) - n, schritt):
        w = x[i:i + n] - np.mean(x[i:i + n])
        if np.sqrt(np.mean(w ** 2)) < 0.02:
            continue
        ac = np.correlate(w, w, "full")[n - 1:]
        if ac[0] <= 0:
            continue
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / ac[0] > 0.45:
            f0.append(sr / k)
    return np.array(f0)


def halbton(f, bezug):
    return 12 * np.log2(f / bezug)


def main(pfad):
    cfg = json.load(open(pfad, encoding="utf-8"))
    zeilen, warn = [], []
    for i, z in enumerate(cfg["dialog"], 1):
        tv.STIMME = cfg["figuren"][z["wer"]]["stimme"]
        ton, _w, zeiten, _q = tv.sprich_abschnitt(z["sprich"], sd.CACHE)
        text = z.get("text") or tv.anzeige_text(z["sprich"])
        dauer = len(ton) / SR
        f0 = tonhoehe(ton)
        med = float(np.median(f0)) if len(f0) else 0.0
        mel = float(np.std(halbton(f0, med))) if len(f0) > 5 else 0.0
        laut = float(20 * np.log10(np.sqrt(np.mean(ton ** 2)) + 1e-9))
        zeilen.append(dict(nr=i, wer=z["wer"], text=text, woerter=len(text.split()), dauer=dauer, f0=med, mel=mel,
                           laut=laut, vor=z.get("vor", 0.12), nach=z.get("nach", 0.0), z=z))
    print("\n Nr  Wer           Wörter  Dauer  Tempo  Tonhöhe  Melodie  Laut   Text")
    for a in zeilen:
        tempo = a["woerter"] / max(0.1, a["dauer"])
        print(f"{a['nr']:3d}  {a['wer'][:12]:12s}  {a['woerter']:5d}  {a['dauer']:5.1f}  {tempo:5.1f}  {a['f0']:6.0f}  "
              f"{a['mel']:6.1f}  {a['laut']:5.1f}  {a['text'][:46]}")
        if a["woerter"] >= 4 and tempo < 2.0:
            warn.append(f"Zeile {a['nr']}: sehr langsam gesprochen ({tempo:.1f} Wörter/s) – wirkt zäh.")
        if a["woerter"] >= 4 and tempo > 4.6:
            warn.append(f"Zeile {a['nr']}: sehr schnell ({tempo:.1f} Wörter/s) – schwer zu verstehen.")
        if a["woerter"] >= 5 and 0 < a["mel"] < 1.6:
            warn.append(f"Zeile {a['nr']}: eintönig (Melodie {a['mel']:.1f} Halbtöne) – andere Regieanweisung oder kürzer.")
        if a["woerter"] > 20 or a["dauer"] > 7.5:
            warn.append(f"Zeile {a['nr']}: zu lang ({a['woerter']} Wörter, {a['dauer']:.1f} s) – in zwei Zeilen teilen.")
        if (a["vor"] > 0.6 or a["nach"] > 0.6) and not any(a["z"].get(k) for k in
                                                         ("grillen_nach", "badumtss", "abgang", "eintritt", "sms")):
            warn.append(f"Zeile {a['nr']}: lange Pause ohne Anlass ({max(a['vor'], a['nach']):.1f} s).")
    # Stimmen vergleichen
    sprecher = {}
    for a in zeilen:
        sprecher.setdefault(a["wer"], []).append(a)
    print("\nStimmen:")
    werte = {}
    for name, zs in sprecher.items():
        f = float(np.median([a["f0"] for a in zs if a["f0"] > 0] or [0]))
        la = float(np.mean([a["laut"] for a in zs]))
        werte[name] = (f, la)
        print(f"  {name:14s} Tonhöhe {f:4.0f} Hz · Lautstärke {la:5.1f} dB · {len(zs)} Zeilen")
    namen = list(werte)
    for i in range(len(namen)):
        for j in range(i + 1, len(namen)):
            a, b = werte[namen[i]], werte[namen[j]]
            if a[0] and b[0] and abs(halbton(a[0], b[0])) < 2.0:
                warn.append(f"Stimmen {namen[i]} und {namen[j]} klingen fast gleich hoch – schwer zu unterscheiden.")
            if abs(a[1] - b[1]) > 4.0:      # nur Hinweis: beim Rendern werden alle Stimmen gleich laut gemischt
                print(f"  Hinweis: Rohaufnahmen von {namen[i]} und {namen[j]} sind unterschiedlich laut "
                      f"({abs(a[1] - b[1]):.1f} dB) – wird beim Rendern ausgeglichen.")
    # Gesprächsfluss
    folge, laengste = 1, 1
    for a, b in zip(zeilen, zeilen[1:]):
        folge = folge + 1 if a["wer"] == b["wer"] else 1
        laengste = max(laengste, folge)
    if laengste > 4:
        warn.append(f"{laengste} Zeilen hintereinander vom selben Sprecher – der andere sollte reagieren.")
    gesamt = sum(a["dauer"] + a["vor"] + a["nach"] for a in zeilen)
    wechsel = sum(1 for a, b in zip(zeilen, zeilen[1:]) if a["wer"] != b["wer"])
    mittel = float(np.mean([a["dauer"] for a in zeilen]))
    print(f"\nGespräch: {len(zeilen)} Zeilen, {wechsel} Sprecherwechsel, im Schnitt {mittel:.1f} s je Zeile, "
          f"Dialog {gesamt:.0f} s")
    if gesamt > 80:
        warn.append(f"Dialog dauert {gesamt:.0f} s – über 80 s springen viele ab; kürzen oder Tempo anheben.")
    if mittel > 3.6:
        warn.append(f"Zeilen im Schnitt {mittel:.1f} s lang – das Hin und Her sollte schneller sein (Ziel unter 3 s).")
    if wechsel / max(1, gesamt) < 0.2:
        warn.append("Wenige Sprecherwechsel – wirkt wie ein Vortrag statt wie ein Gespräch.")
    print()
    if warn:
        for w in warn:
            print("WARNUNG:", w)
        print(f"\n{len(warn)} Warnung(en). Danach die Checkliste reels/SKETCH_PRUEFUNG.md abarbeiten.")
        return 3
    print("Messwerte in Ordnung. Jetzt die Checkliste reels/SKETCH_PRUEFUNG.md abarbeiten.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
