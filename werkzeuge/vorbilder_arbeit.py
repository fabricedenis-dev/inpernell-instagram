#!/usr/bin/env python3
"""Vorbilder sichten: lädt die neuesten/beliebtesten Reels der Konten aus data/vorbilder/<konto>.json NUR zum Ansehen
(vom Inhaber erlaubt, 26.11.2026), schreibt den gesprochenen Text mit und sucht die heraus, in denen es um Arbeit geht.
Ergebnis: vorbilder_bilder/<konto>/arbeit.md (Rangliste mit Mitschrift) – der Ordner ist nicht im Repository,
fremde Videos und Texte werden nie veröffentlicht. Nachgestellt wird Ablauf und Witz, die Sätze werden umformuliert.
Aufruf: python werkzeuge/vorbilder_arbeit.py [konto] [anzahl]"""
import json
import os
import re
import subprocess
import sys

import numpy as np

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WOERTER = ("chef", "job", "bewerb", "gehalt", "arbeit", "kolleg", "büro", "kündig", "urlaub", "meeting", "firma", "kunde",
           "umsatz", "manager", "azubi", "praktik", "überstunden", "feierabend", "homeoffice", "lebenslauf", "vertrag",
           "selbstständig", "mitarbeiter", "schicht", "krank", "rente", "lohn", "steuer", "personal", "stelle", "vorstellung",
           "ausbildung", "betrieb", "kaffee", "montag", "karriere", "beförder", "einstell", "probezeit", "finanzamt")


def main(konto="cartoonslustig", anzahl=30):
    from faster_whisper import WhisperModel
    daten = json.load(open(os.path.join(HIER, "data", "vorbilder", konto + ".json"), encoding="utf-8"))
    ziel = os.path.join(HIER, "vorbilder_bilder", konto, "videos")
    os.makedirs(ziel, exist_ok=True)
    posts = [b for b in daten["beitraege"] if b.get("media_type") == "VIDEO"]
    posts.sort(key=lambda b: -(b.get("like_count") or 0))
    modell = None
    liste = []
    for b in posts[:anzahl]:
        kennung = b["permalink"].rstrip("/").split("/")[-1]
        video, text = os.path.join(ziel, kennung + ".mp4"), os.path.join(ziel, kennung + ".txt")
        if not os.path.exists(text):
            if not os.path.exists(video):
                subprocess.run(["yt-dlp", "-q", "--no-warnings", "--sleep-interval", "2", "-o", video, b["permalink"]],
                               timeout=180)
            if not os.path.exists(video):
                print("nicht ladbar:", kennung)
                continue
            modell = modell or WhisperModel("small", device="cpu", compute_type="int8")
            roh = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", video, "-f", "f32le", "-ac", "1", "-ar", "16000",
                                  "pipe:1"], capture_output=True).stdout
            segs, _ = modell.transcribe(np.frombuffer(roh, np.float32), language="de")
            dauer = len(roh) / 4 / 16000
            open(text, "w", encoding="utf-8").write(f"Dauer {dauer:.0f}s\n" + "\n".join(
                f"[{s.start:5.1f}] {s.text.strip()}" for s in segs))
        inhalt = open(text, encoding="utf-8").read()
        klein = (inhalt + " " + (b.get("caption") or "")).lower()
        treffer = sorted({w for w in WOERTER if w in klein})
        liste.append(dict(kennung=kennung, likes=b.get("like_count") or 0, kommentare=b.get("comments_count") or 0,
                          link=b["permalink"], datum=(b.get("timestamp") or "")[:10], treffer=treffer,
                          dauer=inhalt.split("\n")[0], text=inhalt, caption=(b.get("caption") or "").replace("\n", " ")[:160]))
        print(kennung, liste[-1]["likes"], len(treffer), flush=True)
    liste.sort(key=lambda e: (-(len(e["treffer"]) >= 3), -e["likes"]))
    with open(os.path.join(HIER, "vorbilder_bilder", konto, "arbeit.md"), "w", encoding="utf-8") as f:
        f.write(f"# Vorbilder zum Thema Arbeit: @{konto} (Stand {daten.get('abgerufen')})\n\n")
        for e in liste:
            if len(e["treffer"]) < 3:
                continue
            f.write(f"## {e['likes']} Likes · {e['datum']} · {e['dauer']} · {e['link']}\n"
                    f"Stichworte: {', '.join(e['treffer'])}\nBildtext: {e['caption']}\n\n{e['text']}\n\n")
    print("Arbeitsthemen:", sum(1 for e in liste if len(e["treffer"]) >= 3), "von", len(liste))


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["cartoonslustig"]), *(int(x) for x in sys.argv[2:3]))
