// Bewerbungsseite: liest die Stelle aus Recruitee und legt dort neue Bewerbungen an (Freigabe Inhaber 25.12.2026).
// In Recruitee wird nie etwas geändert oder gelöscht. Hier wird nichts gespeichert und nichts Persönliches protokolliert.
import DATEIEN from "./dateien.js";
import { kurzPdf } from "./pdf.js";
const RT = "https://inpernellgmbh.recruitee.com/api/offers/";
export const MAX = 10 * 1024 * 1024;
const KOPF = {
  "X-Robots-Tag": "noindex", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
  "Strict-Transport-Security": "max-age=31536000", "X-Frame-Options": "DENY",
  "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
};
const mit = (r) => { const n = new Response(r.body, r); for (const k in KOPF) n.headers.set(k, KOPF[k]); return n; };
const json = (o, status = 200) => Response.json(o, { status, headers: { "Cache-Control": "no-store" } });
const text = (f, k, n) => String(f.get(k) || "").trim().slice(0, n);

// Dateityp am Inhalt erkennen, nicht am Namen
export function dateityp(b, name = "") {
  const h = [...b.slice(0, 8)].map((x) => x.toString(16).padStart(2, "0")).join("");
  if (new TextDecoder("latin1").decode(b.slice(0, 1024)).includes("%PDF-")) return "PDF";
  if (h.startsWith("504b0304") && /\.docx$/i.test(name)) return "Word";
  if (h === "d0cf11e0a1b11ae1" && /\.doc$/i.test(name)) return "Word";
  return null;
}
export function pruefeKontakt({ name, tel, mail }) {
  const fehler = {};
  if (name.length < 3 || !/\p{L}/u.test(name)) fehler.name = "Bitte gib deinen Namen ein.";
  if ((tel.match(/\d/g) || []).length < 6 || !/^[\d\s()+/.-]+$/.test(tel)) fehler.tel = "Bitte prüfe deine Handynummer.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(mail)) fehler.mail = "Bitte prüfe deine E-Mail-Adresse.";
  return fehler;
}
async function stelle(slug) {
  const r = await fetch(RT, { cf: { cacheTtl: 300, cacheEverything: true } });
  if (!r.ok) throw new Error("Recruitee " + r.status);
  const o = ((await r.json()).offers || []).find((x) => x.slug === slug && x.status === "published");
  if (!o) return null;
  const s = o.salary || {}, h = o.max_hours_per_week || o.min_hours_per_week;
  return {
    fragen: o.open_questions || [], slug, titel: o.title, ort: o.city || "", stunden: h ? +h : null,
    vollzeit: String(o.employment_type_code || "").startsWith("fulltime"),
    gehalt: s.period === "year" && +s.min > 0 && +s.max > +s.min ? [+s.min, +s.max] : null,
  };
}
// Antworten auf die Pflichtfragen der Stelle; unbekannte Pflichtfragen klärt das Gespräch
export function antworten(fragen, a) {
  return fragen.map((q) => {
    const t = /gehalt/i.test(q.body) ? a.gehalt : /kündigungsfrist/i.test(q.body) ? a.frist : "";
    if (!["text", "string"].includes(q.kind)) return null;
    return t || q.required ? { id: q.id, text: t || "Wird im Gespräch geklärt" } : null;
  }).filter(Boolean);
}
async function anRecruitee(env, s, a, cv, cvName) {
  const f = new FormData(), c = (k, v) => v && f.append(`candidate[${k}]`, v);
  c("name", a.name); c("email", a.mail); c("phone", a.tel); c("referrer", "Instagram-Bewerbungsseite");
  c("cover_letter", [a.ausbildung && "Ausbildung: " + a.ausbildung, a.zeit && "Rückruf gewünscht: " + a.zeit].filter(Boolean).join("\n"));
  f.append("candidate[cv]", cv, cvName);
  antworten(s.fragen, a).forEach((x, i) => { c(`open_question_answers_attributes][${i}][open_question_id`, String(x.id)); c(`open_question_answers_attributes][${i}][content`, x.text); });
  const r = await fetch(`${RT}${encodeURIComponent(s.slug)}/candidates?async=true`, { method: "POST", body: f, headers: { Accept: "application/json", ...(env.RT_TOKEN ? { "X-Careers-Sites-Token": env.RT_TOKEN } : {}) } });
  if (r.ok) return { ok: true };
  const j = await r.json().catch(() => ({})), ef = Object.keys(j.error_fields || {});
  console.error("Recruitee", r.status, ef.join(",")); // nur Feldnamen, keine Inhalte
  if (r.status === 422) { const felder = {}; if (ef.includes("email")) felder.mail = "Bitte prüfe deine E-Mail-Adresse."; if (ef.includes("phone")) felder.tel = "Bitte prüfe deine Handynummer."; return { status: 422, fehler: ef.includes("cv") ? "Diese Datei konnte nicht gelesen werden. Bitte versuche es mit einer PDF." : "Bitte gehe zurück und prüfe deine Kontaktdaten.", felder }; }
  return { status: 502, fehler: "Das hat gerade nicht geklappt. Bitte versuche es noch einmal." };
}
export default {
  async fetch(req, env) {
    const u = new URL(req.url), offen = env.STELLEN.split(",").map((x) => x.trim());
    try {
      if (u.pathname === "/api/stelle" && req.method === "GET") {
        const slug = u.searchParams.get("job") || offen[0];
        const s = offen.includes(slug) ? await stelle(slug) : null;
        if (s) delete s.fragen;
        return mit(s ? json(s) : json({ fehler: "Diese Stelle ist nicht mehr online." }, 404));
      }
      if (u.pathname === "/api/bewerben" && req.method === "POST") {
        if (req.headers.get("Origin") !== u.origin) return mit(json({ fehler: "Nicht erlaubt." }, 403));
        if (env.BREMSE && !(await env.BREMSE.limit({ key: req.headers.get("CF-Connecting-IP") || "?" })).success) return mit(json({ fehler: "Zu viele Versuche. Bitte warte eine Minute." }, 429));
        const len = +(req.headers.get("Content-Length") || 0);
        if (!len) return mit(json({ fehler: "Bitte versuche es noch einmal." }, 411));
        if (len > MAX + 65536) return mit(json({ fehler: "Die Datei ist zu groß. Möglich sind höchstens 10 MB." }, 413));
        const f = await req.formData();
        if (!offen.includes(text(f, "job", 200))) return mit(json({ fehler: "Diese Stelle ist nicht mehr online." }, 404));
        const art = text(f, "art", 20);
        if (!["kontakt", "rueckruf", "bewerbung"].includes(art)) return mit(json({ fehler: "Ungültige Anfrage." }, 400));
        if (text(f, "website", 50)) return mit(json({ ok: true })); // unsichtbares Feld: füllen nur Automaten aus
        const a = { name: text(f, "name", 120), tel: text(f, "tel", 40), mail: text(f, "mail", 200), ausbildung: text(f, "ausbildung", 80), frist: text(f, "frist", 80), gehalt: text(f, "gehalt", 80), zeit: text(f, "zeit", 40) };
        const felder = pruefeKontakt(a);
        if (Object.keys(felder).length) return mit(json({ fehler: "Bitte prüfe deine Angaben.", felder }, 422));
        if (art === "kontakt") return mit(json({ ok: true })); // nur Prüfung, noch nichts übertragen
        let cv, cvName;
        const s = await stelle(text(f, "job", 200));
        if (!s) return mit(json({ fehler: "Diese Stelle ist nicht mehr online." }, 404));
        if (art === "bewerbung") {
          cv = f.get("cv");
          if (!cv || typeof cv === "string" || !cv.size) return mit(json({ fehler: "Bitte wähle deinen Lebenslauf aus." }, 422));
          if (cv.size > MAX) return mit(json({ fehler: "Die Datei ist zu groß. Möglich sind höchstens 10 MB." }, 413));
          if (!dateityp(new Uint8Array(await cv.slice(0, 1024).arrayBuffer()), cv.name)) return mit(json({ fehler: "Bitte wähle eine PDF- oder Word-Datei." }, 415));
          cvName = cv.name; if (!/\.(pdf|docx?)$/i.test(cvName)) cvName = "Lebenslauf.pdf";
        } else {
          // Recruitee verlangt bei jeder Stelle eine Datei: ohne Lebenslauf eine klar benannte Kurzbewerbung
          cv = new Blob([kurzPdf(s, a)], { type: "application/pdf" }); cvName = "Kurzbewerbung-ohne-Lebenslauf.pdf";
        }
        const e = await anRecruitee(env, s, a, cv, cvName);
        return mit(e.ok ? json({ ok: true }) : json({ fehler: e.fehler, felder: e.felder }, e.status));
      }
      if (u.pathname.startsWith("/api/")) return mit(json({ fehler: "Nicht gefunden." }, 404));
      const d = DATEIEN[u.pathname === "/" ? "/index.html" : u.pathname];
      if (!d || !["GET", "HEAD"].includes(req.method)) return mit(new Response("Nicht gefunden", { status: 404 }));
      return mit(new Response(Uint8Array.from(atob(d[1]), (c) => c.charCodeAt(0)), { headers: { "Content-Type": d[0], "Cache-Control": /woff|png/.test(d[0]) ? "public, max-age=86400" : "no-cache" } }));
    } catch (e) { console.error(String(e?.message || e)); return mit(json({ fehler: "Das hat gerade nicht geklappt. Bitte versuche es noch einmal." }, 502)); }
  },
};
