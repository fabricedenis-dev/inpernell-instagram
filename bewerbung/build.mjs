// Packt die Dateien aus public/ in src/dateien.js (der getrennte Datei-Upload zu Cloudflare geht aus der Cloud-Sitzung nicht)
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
const T = { html: "text/html; charset=utf-8", css: "text/css; charset=utf-8", js: "text/javascript; charset=utf-8", png: "image/png", woff: "font/woff" };
const p = new URL("./public/", import.meta.url), o = {};
for (const f of readdirSync(p)) o["/" + f] = [T[f.split(".").pop()], readFileSync(new URL(f, p)).toString("base64")];
writeFileSync(new URL("./src/dateien.js", import.meta.url), "// erzeugt von build.mjs\nexport default " + JSON.stringify(o) + ";\n");
