// Kleine einseitige PDF mit den Angaben aus der Bewerbungsseite (ohne Zusatzpakete)
const EXTRA = { "€": 0x80, "–": 0x96, "„": 0x84, "“": 0x93 };
const w = (t) => [...String(t)].map((c) => {
  let n = EXTRA[c] ?? c.codePointAt(0);
  if (n > 255) { const g = c.normalize("NFD").codePointAt(0); n = { "ł": 108, "Ł": 76, "ı": 105 }[c] ?? (g < 256 ? g : 63); }
  const z = String.fromCharCode(n); return "()\\".includes(z) ? "\\" + z : n < 32 ? " " : z;
}).join("");
export function kurzPdf(s, a) {
  const Z = [["F2", 18, "Kurzbewerbung ohne Lebenslauf"], ["F1", 12, `${s.titel}${s.ort ? ", " + s.ort : ""}`], null, ...[["Name", a.name], ["Telefon", a.tel], ["E-Mail", a.mail], ["Rückruf gewünscht", a.zeit], ["Ausbildung", a.ausbildung], ["Kündigungsfrist", a.frist], ["Gehaltswunsch", a.gehalt]].filter((x) => x[1]).map(([k, v]) => ["F1", 12, `${k}: ${v}`]), null, ["F1", 10, "Automatisch erstellt über die Inpernell-Bewerbungsseite. Der Lebenslauf fehlt noch."]];
  let y = 780; const text = Z.map((z) => { y -= 26; return z ? `BT /${z[0]} ${z[1]} Tf 60 ${y} Td (${w(z[2])}) Tj ET` : ""; }).join("\n");
  const font = (n) => `<</Type/Font/Subtype/Type1/BaseFont/${n}/Encoding/WinAnsiEncoding>>`;
  const O = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>", "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R/F2 6 0 R>>>>>>", `<</Length ${text.length}>>stream\n${text}\nendstream`, font("Helvetica"), font("Helvetica-Bold")];
  let p = "%PDF-1.4\n"; const x = O.map((o, i) => { const n = p.length; p += `${i + 1} 0 obj\n${o}\nendobj\n`; return n; }), start = p.length;
  p += `xref\n0 7\n0000000000 65535 f \n${x.map((n) => String(n).padStart(10, "0") + " 00000 n \n").join("")}trailer\n<</Size 7/Root 1 0 R>>\nstartxref\n${start}\n%%EOF`;
  return Uint8Array.from(p, (c) => c.charCodeAt(0));
}
