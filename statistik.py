#!/usr/bin/env python3
"""Inpernell – Instagram-Statistik auslesen (nur lesen, nichts veröffentlichen).

Gibt Konto- und Beitragszahlen als JSON aus. Im Workflow wird die Ausgabe verschlüsselt (öffentliches Repo:
die Zahlen sollen nicht offen im Protokoll stehen). Umgebungsvariablen wie agent.py: IG_ACCESS_TOKEN, IG_USER_ID.
"""
import json
import os
import sys
import time
import urllib.parse

import agent

METRIKEN = {
    "REELS": ["reach", "views", "likes", "comments", "saved", "shares", "total_interactions",
              "ig_reels_avg_watch_time", "ig_reels_video_view_total_time"],
    "FEED": ["reach", "views", "likes", "comments", "saved", "shares", "total_interactions"],
    "STORY": ["reach", "views", "replies", "shares", "total_interactions", "navigation"],
}


def hole(basis, pfad, token, **params):
    return agent.http(f"{basis}/{pfad}?" + urllib.parse.urlencode({**params, "access_token": token}), versuche=1)


def insights(basis, media_id, token, metriken):
    erg, fehler = {}, []
    try:
        d = hole(basis, f"{media_id}/insights", token, metric=",".join(metriken))
        for m in d.get("data", []):
            erg[m["name"]] = (m.get("values") or [{}])[0].get("value", m.get("total_value", {}).get("value"))
        return erg, fehler
    except Exception:
        pass
    for m in metriken:                      # einzeln, falls eine Kennzahl nicht erlaubt ist
        try:
            d = hole(basis, f"{media_id}/insights", token, metric=m)
            for x in d.get("data", []):
                erg[x["name"]] = (x.get("values") or [{}])[0].get("value", x.get("total_value", {}).get("value"))
        except Exception as e:
            fehler.append(f"{m}: {str(e)[:120]}")
    return erg, fehler


def _aufteilung(eintrag):
    """total_value mit breakdown=follow_type -> {"FOLLOWER": n, "NON_FOLLOWER": n, ...}; sonst {}."""
    erg = {}
    for br in (eintrag.get("total_value") or {}).get("breakdowns", []) or []:
        for r in br.get("results", []) or []:
            erg["/".join(str(x) for x in r.get("dimension_values", []))] = r.get("value")
    return erg


def konto_je_tag(basis, ig_id, token, jetzt, tage=7):
    """Kontozahlen je Kalendertag (UTC) für die letzten vollen Tage: neue Follower und Entfolgungen, Profilaufrufe,
    Reichweite getrennt nach Followern und Nicht-Followern. Fehler je Kennzahl werden kurz vermerkt."""
    erg, fehler = {}, {}
    mitternacht = jetzt - jetzt % 86400
    for i in range(1, tage + 1):
        von, bis = mitternacht - i * 86400, mitternacht - (i - 1) * 86400
        tag = time.strftime("%Y-%m-%d", time.gmtime(von))
        e = erg.setdefault(tag, {})
        for m, zerlegt in (("follows_and_unfollows", True), ("reach", True), ("profile_views", False),
                           ("views", False), ("accounts_engaged", False)):
            if m in fehler:                              # einmal abgelehnt: nicht für jeden Tag erneut versuchen
                continue
            try:
                extra = {"breakdown": "follow_type"} if zerlegt else {}
                d = hole(basis, f"{ig_id}/insights", token, metric=m, period="day", metric_type="total_value",
                         since=von, until=bis, **extra)
                for x in d.get("data", []):
                    e[m] = (x.get("total_value") or {}).get("value")
                    if zerlegt:
                        e[m + "_nach_typ"] = _aufteilung(x)
            except Exception as ex:
                fehler[m] = str(ex)[:160]
    return {"tage": erg, "fehler": fehler}


def main():
    token = os.environ["IG_ACCESS_TOKEN"].strip()
    basis, ig_id, name = agent.instagram_konto(token)
    out = {"konto": name, "abgerufen": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())}
    out["profil"] = hole(basis, ig_id, token, fields="followers_count,follows_count,media_count")
    konto = {}
    jetzt = int(time.time())
    for m in ["reach", "views", "accounts_engaged", "total_interactions", "profile_links_taps", "follows_and_unfollows",
              "profile_views", "website_clicks"]:
        try:
            d = hole(basis, f"{ig_id}/insights", token, metric=m, period="day", metric_type="total_value",
                     since=jetzt - 7 * 86400, until=jetzt)
            konto[m] = [x.get("total_value") for x in d.get("data", [])]
        except Exception as e:
            konto[m] = f"Fehler: {str(e)[:120]}"
    out["konto_7_tage"] = konto
    out["konto_tage"] = konto_je_tag(basis, ig_id, token, jetzt)
    beitraege = []
    media = hole(basis, f"{ig_id}/media", token, limit=30,
                 fields="id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count")
    for m in media.get("data", []):
        art = "REELS" if m.get("media_product_type") == "REELS" else "FEED"
        werte, fehler = insights(basis, m["id"], token, METRIKEN[art])
        beitraege.append({"id": m["id"], "zeit": m.get("timestamp"), "art": art, "typ": m.get("media_type"),
                          "titel": (m.get("caption") or "").split("\n")[0][:90], "likes": m.get("like_count"),
                          "kommentare": m.get("comments_count"), "insights": werte, "fehler": fehler})
    # Wie viele Leute sind über einen Beitrag aufs Profil gegangen bzw. gefolgt (nur neuere Beiträge, getrennt
    # abgefragt, weil nicht jedes Format diese Kennzahlen kennt).
    for b in beitraege:
        if b.get("zeit") and time.time() - time.mktime(time.strptime(b["zeit"][:19], "%Y-%m-%dT%H:%M:%S")) < 21 * 86400:
            for m in ("follows", "profile_visits"):
                try:
                    d = hole(basis, f"{b['id']}/insights", token, metric=m)
                    for x in d.get("data", []):
                        b["insights"][x["name"]] = (x.get("values") or [{}])[0].get("value", x.get("total_value", {}).get("value"))
                except Exception:
                    pass
    out["beitraege"] = beitraege
    stories = []
    try:
        for s in hole(basis, f"{ig_id}/stories", token, fields="id,timestamp,media_type").get("data", []):
            werte, fehler = insights(basis, s["id"], token, METRIKEN["STORY"])
            stories.append({"id": s["id"], "zeit": s.get("timestamp"), "insights": werte, "fehler": fehler})
    except Exception as e:
        stories = f"Fehler: {str(e)[:120]}"
    out["stories_aktiv"] = stories
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
