# Bewerbungsseite (Testversion)
Handyseite mit einer Frage je Bildschirm und Lebenslauf-Upload. Eigener Cloudflare-Worker, getrennt von Lotse und `docs/`.

- Testadresse: https://inpernell-bewerbung-test.fabrice-denis.workers.dev (`?job=<slug>`), nicht in Instagram verlinkt.
- Offene Stellen: `STELLEN` in `wrangler.jsonc`.
- Legt Bewerbungen in Recruitee an (Freigabe Inhaber 25.12.2026), ändert oder löscht dort nichts. Hier wird nichts gespeichert.
- Ohne Lebenslauf (Rückruf) entsteht eine „Kurzbewerbung ohne Lebenslauf“ als PDF, weil Recruitee eine Datei verlangt.
- Ab 10.02.2027 verlangt Recruitee einen Schlüssel: als Secret `RT_TOKEN` hinterlegen.
- Ausliefern: im Ordner `bewerbung/` `npx wrangler@4.162.0 deploy`.
- Offen vor dem Start: Datenschutztext, Test am iPhone in der Instagram-App, alle Stellen, Verlinkung.
