"use strict";
// Bewerbungsseite: eine Frage je Bildschirm. Angaben bleiben bis zum Absenden nur auf dem Handy (sessionStorage),
// weil der Instagram-Browser die Seite beim Auswählen einer Datei manchmal neu lädt.
const app = document.getElementById("app"), SK = "bewerbung";
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const eur = (n) => Math.round(n).toLocaleString("de-DE");
let J = null, datei = null, A = {};
try { A = JSON.parse(sessionStorage.getItem(SK)) || {}; } catch (e) { A = {}; }
const merke = () => { try { sessionStorage.setItem(SK, JSON.stringify(A)); } catch (e) {} };
const seite = () => location.hash.slice(1) || "start";
const zu = (s) => { location.hash = s; };
const zurueck = '<button class="z" type="button" data-z>‹ Zurück</button>';
const kopf = (r, p) => `<div class="h"><img src="/logo.png" alt="Inpernell"><span>${r}</span></div>${p ? `<div class="bar"><i style="width:${p * 20}%"></i></div>` : ""}`;
const wahl = (k, L, w) => L.map((x) => `<button type="button" class="o${A[k] === x ? " on" : ""}" data-k="${k}" data-v="${esc(x)}" data-w="${w}"><span>${esc(x)}</span><span aria-hidden="true">${A[k] === x ? "✓" : "›"}</span></button>`).join("");
const wir = (t) => `<div class="w"><img src="/logo_emblem.png" alt=""><p><b>Inpernell</b><br>${t}</p></div>`;
const frage = (n, h, s, b, f = zurueck) => `${kopf(`Schritt ${n} von 5`, n)}<div class="c"><h1 tabindex="-1">${h}</h1><p class="s">${s}</p>${b}<div class="e">${f}</div></div>`;
const feld = (k, l, t, a, m) => `<label class="l" for="${k}">${l}</label><input class="f" id="${k}" name="${k}" type="${t}" autocomplete="${a}" inputmode="${m}" value="${esc(A[k])}" maxlength="200"><p class="err" id="e-${k}" hidden></p>`;
function gehaltWahl() {
  if (!J.gehalt) return ["Bis 40.000 €", "40.000 – 50.000 €", "50.000 – 60.000 €", "Mehr als 60.000 €", "Möchte ich lieber besprechen"];
  const [a, b] = J.gehalt, m = Math.round((a + b) / 2000) * 1000;
  return [`Bis ${eur(a)} €`, `${eur(a)} – ${eur(m)} €`, `${eur(m)} – ${eur(b)} €`, `Mehr als ${eur(b)} €`, "Möchte ich lieber besprechen"];
}
const V = {
  start: () => `<div class="hero"><img src="/logo.png" alt="Inpernell"></div><div class="c"><h1 tabindex="-1">${esc(J.titel)}</h1><p class="ort">${esc(J.ort)}</p>
<div class="k">${J.gehalt ? `<div><small>Jahresgehalt</small>${eur(J.gehalt[0])} – ${eur(J.gehalt[1])} €</div>` : ""}<div><small>Arbeitszeit</small>${J.vollzeit ? "Vollzeit" : "Nach Absprache"}${J.stunden ? ` · ${J.stunden} h` : ""}</div></div>
<p>Bewirb dich mit ein paar Fingertipps, ohne Anschreiben. Danach melden wir uns persönlich bei dir.</p>
<div class="e"><button class="b" type="button" data-weg="bewerbung">Jetzt bewerben</button><button class="b2" type="button" data-weg="rueckruf">Ruft mich lieber an</button><p class="n">Festanstellung, keine Zeitarbeit. Für dich kostenlos.</p><p class="n"><a href="https://www.inpernell.de/impressum/">Impressum</a> · <a href="https://www.inpernell.de/datenschutz/">Datenschutz</a></p></div></div>`,
  ausbildung: () => frage(1, "Hast du eine passende Ausbildung?", "Es zählt auch ein ähnlicher Beruf.", wahl("ausbildung", ["Ja, abgeschlossen", "Nein, aber Berufserfahrung", "Nein, ich möchte quer einsteigen"], "frist")),
  frist: () => frage(2, "Wie lange ist deine Kündigungsfrist?", "Eine ungefähre Angabe reicht.", wahl("frist", ["Ich kann sofort anfangen", "Bis 1 Monat", "Bis 3 Monate", "Länger als 3 Monate", "Weiß ich nicht genau"], "gehalt")),
  gehalt: () => frage(3, "Was möchtest du verdienen?", J.gehalt ? `Für diese Stelle sind ${eur(J.gehalt[0])} – ${eur(J.gehalt[1])} € im Jahr vorgesehen.` : "Gemeint ist dein Bruttogehalt im Jahr.", wahl("gehalt", gehaltWahl(), "kontakt")),
  kontakt: () => { const r = A.weg === "rueckruf"; return `${kopf(r ? "Rückruf" : "Schritt 4 von 5", r ? 0 : 4)}<form class="c" id="kf" novalidate><h1 tabindex="-1">Wie erreichen wir dich?</h1><p class="s">${r ? "Wir rufen dich persönlich zurück." : "Damit wir uns bei dir melden können."}</p>${feld("name", "Vor- und Nachname", "text", "name", "text")}${feld("tel", "Handynummer", "tel", "tel", "tel")}${feld("mail", "E-Mail", "email", "email", "email")}<input name="website" tabindex="-1" autocomplete="off" aria-hidden="true" class="hp"><div class="e"><p class="err" id="fehler" role="alert"></p><button class="b">Weiter</button><p class="n">Wir nutzen deine Angaben für deine Bewerbung.<br><a href="https://www.inpernell.de/datenschutz/" target="_blank" rel="noopener">Datenschutzhinweise lesen</a></p>${zurueck}</div></form>`; },
  lebenslauf: () => frage(5, "Hast du deinen Lebenslauf zur Hand?", "Er muss nicht perfekt sein.", `<div class="up"><i aria-hidden="true">${datei ? "✓" : "↑"}</i><b>${datei ? esc(datei.name) : "Lebenslauf auswählen"}</b><span>${datei ? "Antippen, um ihn zu ändern" : "PDF oder Word, höchstens 10 MB"}</span><input type="file" id="cv" aria-label="Lebenslauf auswählen"></div><button class="b2" type="button" data-zu="rueckruf">Ich habe gerade keinen</button>`, `<p class="err" id="fehler" role="alert"></p><button class="b" type="button" id="ab"${datei ? "" : " disabled"}>Bewerbung absenden</button>${zurueck}`),
  rueckruf: () => `${kopf("Rückruf")}<div class="c"><h1 tabindex="-1">${A.weg === "rueckruf" ? "Wir rufen dich an." : "Kein Problem, wir rufen dich an."}</h1><p class="s">Wann passt es dir am besten?</p>${wahl("zeit", ["Vormittags", "Nachmittags", "Nach 17 Uhr", "Egal"], "rueckruf")}${wir("Wir melden uns persönlich bei dir.")}<div class="e"><p class="err" id="fehler" role="alert"></p><button class="b" type="button" id="rr"${A.zeit ? "" : " disabled"}>Rückruf anfordern</button>${zurueck}</div></div>`,
  danke: () => { const r = A.fertig === "rueckruf"; return `${kopf("")}<div class="c"><h1 tabindex="-1">Danke, ${esc(A.vorname)}! ${r ? "Wir rufen dich an." : "Deine Bewerbung ist da."}</h1><p class="s">${esc(J.titel)}${J.ort ? " in " + esc(J.ort) : ""}</p><div class="d"><b>So geht es weiter</b><p>Wir schauen uns deine Angaben an.</p><p>Wir melden uns persönlich bei dir.</p><p>Wenn es passt, stellen wir dich vor.</p></div>${wir("Personalberatung für Fach- und Führungskräfte")}<div class="e"><button class="b" type="button" id="teilen">Stelle an Freunde schicken</button><a class="b2" href="https://www.inpernell.de/jobboerse/">Alle offenen Stellen ansehen</a></div></div>`; },
};
function zeige() {
  let s = seite(); if (!V[s]) s = "start";
  const kontaktOk = A.name && A.tel; // niemand landet ohne Kontaktdaten auf einer späteren Seite
  if (["lebenslauf", "rueckruf"].includes(s) && !kontaktOk) s = "start";
  if (s === "danke" && !A.fertig) s = "start";
  app.innerHTML = V[s](); window.scrollTo(0, 0); const h = app.querySelector("h1"); if (h && s !== "start") h.focus({ preventScroll: true });
}
async function sende(art, knopf, extra = {}) {
  const f = new FormData(), aus = document.getElementById("fehler"), alt = knopf.textContent;
  Object.entries({ job: J.slug, art, weg: A.weg, name: A.name, tel: A.tel, mail: A.mail, ausbildung: A.ausbildung, frist: A.frist, gehalt: A.gehalt, zeit: art === "rueckruf" ? A.zeit : "", website: A.website }).forEach(([k, v]) => v && f.append(k, v));
  Object.entries(extra).forEach(([k, v]) => f.append(k, v, v.name));
  knopf.disabled = true; knopf.textContent = "Wird gesendet …"; if (aus) aus.textContent = "";
  try {
    const r = await fetch("/api/bewerben", { method: "POST", body: f }), j = await r.json();
    if (r.ok && j.ok) return j;
    if (aus) aus.textContent = j.fehler || "Das hat nicht geklappt.";
    Object.entries(j.felder || {}).forEach(([k, t]) => { const p = document.getElementById("e-" + k), i = document.getElementById(k); if (p) { p.textContent = t; p.hidden = false; i.classList.add("x"); } });
  } catch (e) { if (aus) aus.textContent = "Keine Verbindung. Bitte versuche es noch einmal."; }
  knopf.disabled = false; knopf.textContent = alt; return null;
}
function fertig(art) { A = { fertig: art, job: J.slug, vorname: A.name.trim().split(/\s+/)[0], weg: A.weg }; datei = null; merke(); location.replace("#danke"); }
app.addEventListener("click", async (ev) => {
  const t = ev.target.closest("button"); if (!t) return; const d = t.dataset;
  if ("z" in d) return history.back();
  if (d.weg) { if (A.fertig) A = {}; A.weg = d.weg; merke(); return zu(d.weg === "rueckruf" ? "kontakt" : "ausbildung"); }
  if (d.k) { A[d.k] = d.v; merke(); return d.w === seite() ? zeige() : zu(d.w); }
  if (d.zu) return zu(d.zu);
  if (t.id === "ab" && datei) { const j = await sende("bewerbung", t, { cv: datei }); if (j) fertig("bewerbung"); }
  if (t.id === "rr" && A.zeit) { if (await sende("rueckruf", t)) fertig("rueckruf"); }
  if (t.id === "teilen") {
    const url = location.origin + "/?job=" + encodeURIComponent(J.slug);
    try { if (navigator.share) await navigator.share({ title: J.titel, text: `${J.titel} in ${J.ort}`, url }); else { await navigator.clipboard.writeText(url); t.textContent = "Link kopiert"; } } catch (e) {}
  }
});
app.addEventListener("submit", async (ev) => {
  ev.preventDefault(); const f = ev.target; ["name", "tel", "mail"].forEach((k) => { A[k] = f.elements[k].value.trim(); A.website = f.elements.website.value; f.elements[k].classList.remove("x"); document.getElementById("e-" + k).hidden = true; }); merke();
  if (await sende("kontakt", f.querySelector(".b"))) zu(A.weg === "rueckruf" ? "rueckruf" : "lebenslauf");
});
app.addEventListener("change", (ev) => {
  if (ev.target.id !== "cv" || !ev.target.files[0]) return; const d = ev.target.files[0], z = (t) => { datei = null; zeige(); document.getElementById("fehler").textContent = t; };
  if (d.size > 10 * 1024 * 1024) return z("Die Datei ist zu groß. Möglich sind höchstens 10 MB.");
  if (!/\.(pdf|docx?)$/i.test(d.name) && d.type !== "application/pdf") return z("Bitte wähle eine PDF- oder Word-Datei.");
  datei = d; zeige();
});
window.addEventListener("hashchange", zeige);
fetch("/api/stelle" + (new URLSearchParams(location.search).get("job") ? "?job=" + encodeURIComponent(new URLSearchParams(location.search).get("job")) : "")).then(async (r) => {
  const j = await r.json(); if (!r.ok) throw new Error(j.fehler);
  if (A.job && A.job !== j.slug) A = {}; J = j; A.job = j.slug; merke(); document.title = j.titel + " – Inpernell"; zeige();
}).catch((e) => { app.innerHTML = `<p class="lade">${esc(e.message || "Die Seite konnte nicht geladen werden.")}<br><br><a href="https://www.inpernell.de/jobboerse/">Alle offenen Stellen ansehen</a></p>`; });
