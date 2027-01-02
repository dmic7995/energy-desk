// Two series, one path: a two-pen chart recorder (anatomy skill, framework-free path).
// A carriage rides a time rail. A collar on its mast rides up and down with series A, and the boom it carries
// writes A on the back wall; a block on the boom slides in depth with series B, and its plumb line writes B on
// the floor sheet. The block itself traces the joint path in the air. A dial gauge reads the 60-day correlation
// of daily log returns at the carriage's date. The pair and its data load in the page: ?a=GOLD&b=SILVER&n=252.
// Build: ANATOMY_DIR=<anatomy skill folder> node build.mjs [--light]   (writes index.html or index-light.html)
import { writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { homedir } from "node:os";

const KIT = process.env.ANATOMY_DIR || join(homedir(), "ai-skills-library/vendor/anatomy");
const k = await import(pathToFileURL(join(KIT, "kit/iso-kit.mjs")).href);
const { kitScript } = await import(pathToFileURL(join(KIT, "scripts/inline-kit.mjs")).href);
const HERE = dirname(fileURLToPath(import.meta.url));
const theme = process.argv.includes("--light") ? "light" : "dark";
const WIDTH = 640, HEIGHT = 430;

// ---- world (units ~ px; x = time, y = depth with the wall at the back, z = up)
const PLATE = { x: -150, y: -74, w: 300, d: 168, r: 8 }, PLATE_H = 10, FOOT_H = 5;
const X0 = -120, X1 = 120;                       // time span
const WALL = { x: -132, y: -70, w: 264, d: 7, r: 1.2 }, WALL_H = 128, WALL_FACE = WALL.y + WALL.d;
const Z0 = 14, Z1 = 116;                          // series A on the wall
const SHEET = { x: -128, y: -56, w: 256, d: 80, r: 1.5 };
const B_BACK = -50, B_FRONT = 18;                 // series B on the floor: higher B sits further back
const RAILS = [36, 48], RAIL_FROM = -138, RAIL_TO = 138;
const CAR = { x: -14, y: 30, w: 28, d: 24, r: 3 }, CAR_Z = 3, CAR_TOP = 9;
const MAST = [0, 42], MAST_TOP = 126, Z_REST = 64;
const DIAL = [120, 74], DIAL_R = 13, DIAL_Z = 14, DIAL_H = 6, DIAL_TOP = DIAL_Z + DIAL_H;
const RULER = { x: -138, y: 76, w: 218, d: 7, r: 1 };

const P = k.fitProjection([...k.boxCorners(PLATE, -PLATE_H - FOOT_H, 0), [WALL.x, WALL.y, WALL_H + 2], [WALL.x + WALL.w, WALL.y, WALL_H + 2], [MAST[0] + X1, MAST[1], MAST_TOP + 2]],
  WIDTH, HEIGHT, { pad: 26, azimuth: 38 });
const at = (p) => k.iso(p, P);
const S = (paths, style) => k.solidSvg(paths, style);
const L = (d, style) => k.lineSvg(d, style);
const D = (pts, style) => k.dotsSvg(pts, style);
const poly = (pts) => k.pathOf(pts.map(at));
const byDepth = (pts) => [...pts].sort((a, b) => k.depthOf([a[0], a[1], 0], P) - k.depthOf([b[0], b[1], 0], P));

function base() {
  const out = [`<path class="iso-halo" d="${k.haloOf(PLATE, -PLATE_H - FOOT_H, PLATE_H, P)}"/>`];
  for (const [x, y] of byDepth(k.corners(PLATE, 20))) {
    out.push(S(k.cylinder(x, y, 7, -PLATE_H - FOOT_H, 1.6, P, 28), { tone: "lo" }));
    out.push(S(k.cylinder(x, y, 5.4, -PLATE_H - FOOT_H + 1.6, FOOT_H - 1.6, P, 28), { tone: "mid" }));
  }
  out.push(S(k.slabOf(PLATE, -PLATE_H, PLATE_H, P, 8, 1.6), { tone: "mid" }));
  out.push(L(k.planOutline(k.insetPlan(PLATE, 5), 0, P), { tone: "lo" }));
  const screws = k.corners(PLATE, 10);
  out.push(L(screws.map(([x, y]) => k.ring(x, y, 2.2, 0, P, 16)).join(""), { tone: "lo" }), D(screws.map(([x, y]) => at([x, y, 0])), { size: 0.5 }));
  // time ruler along the front edge, one tick per 4 units, a major every 5th
  out.push(S(k.slabOf(RULER, 0, 0.6, P, 3), { tone: "lo", crease: "none" }));
  const t = k.topTicks(RULER.x + 4, RULER.x + RULER.w - 4, 4, 5, RULER.y + 0.8, 0.6, [2, 3.6], P);
  out.push(L(t.minor, { tone: "lo" }), L(t.major, { tone: "mid" }), D([at([RULER.x + 2, RULER.y + 3.5, 0.6]), at([RULER.x + RULER.w - 2, RULER.y + 3.5, 0.6])], { size: 0.45 }));
  // floor sheet for series B, held by four clips, with faint rules every 17 units of depth
  out.push(S(k.slabOf(SHEET, 0, 0.6, P, 3), { tone: "hi", crease: "none", flat: true }));
  for (const y of [-39, -22, -5, 12]) out.push(L(k.lineOnTop([SHEET.x, y], [SHEET.x + SHEET.w, y], 0.6, P), { tone: "faint" }));
  for (const [x, y] of k.corners(SHEET, 4)) out.push(S(k.slabOf({ x: x - 3, y: y - 2, w: 6, d: 4, r: 0.8 }, 0.6, 1.2, P, 3), { tone: "mid" }), D([at([x, y, 1.8])], { size: 0.4 }));
  return out.join("");
}

function wall() {
  const out = [];
  out.push(S(k.slabOf(WALL, 0, WALL_H, P, 3, 0.6), { tone: "mid" }));
  for (const x of [WALL.x + 10, WALL.x + WALL.w - 10]) {   // two braces behind the board's feet
    out.push(S(k.slabOf({ x: x - 3, y: WALL.y + WALL.d, w: 6, d: 12, r: 1 }, 0, 10, P, 3, 0.4), { tone: "mid" }));
    out.push(D([at([x, WALL.y + WALL.d + 9, 10])], { size: 0.45 }));
  }
  // the wall sheet for series A, on the board's front face, with rules every 17 units of height
  const y = WALL_FACE + 0.3, x0 = WALL.x + 4, x1 = WALL.x + WALL.w - 4;
  out.push(S(k.slabOf({ x: x0, y: WALL_FACE, w: x1 - x0, d: 0.6, r: 0.2 }, 4, WALL_H - 8, P, 2), { tone: "hi", crease: "none" }));
  for (let z = Z0; z <= Z1 + 0.1; z += 17) out.push(L(poly([[x0, y, z], [x1, y, z]]), { tone: "faint" }));
  out.push(D([[x0 + 3, WALL_H - 7], [x1 - 3, WALL_H - 7], [x0 + 3, 7], [x1 - 3, 7]].map(([x, z]) => at([x, y, z])), { size: 0.45 }));
  return out.join("");
}

function rails() {
  const out = [];
  for (const y of RAILS) {
    out.push(S(k.slabOf({ x: RAIL_FROM, y: y - 2.5, w: RAIL_TO - RAIL_FROM, d: 5, r: 1 }, 0, 3, P, 3, 0.4), { tone: "mid" }));
    out.push(D([RAIL_FROM + 6, RAIL_TO - 6].map((x) => at([x, y, 3])), { size: 0.4 }));
  }
  for (const x of [RAIL_FROM - 5, RAIL_TO]) {
    out.push(S(k.slabOf({ x, y: RAILS[0] - 7, w: 5, d: RAILS[1] - RAILS[0] + 14, r: 1.2 }, 0, 7, P, 3, 0.5), { tone: "mid" }));
    out.push(D([at([x + 2.5, RAILS[0] - 3, 7]), at([x + 2.5, RAILS[1] + 3, 7])], { size: 0.45 }));
  }
  return out.join("");
}

function dial() {
  const [x, y] = DIAL, out = [];
  out.push(S(k.slabOf({ x: x - 10, y: y - 10, w: 20, d: 20, r: 2 }, 0, 4, P, 4, 0.5), { tone: "mid" }));
  out.push(S(k.cylinder(x, y, 2.6, 4, DIAL_Z - 4, P, 20), { tone: "mid" }));
  out.push(S(k.cylinder(x, y, DIAL_R, DIAL_Z, DIAL_H, P, 64, 0.6), { tone: "hi", crease: "lo" }));
  out.push(L(k.knurl(x, y, DIAL_R, DIAL_TOP - 2.6, DIAL_TOP, 72, P, 0.3), { tone: "lo" }));
  out.push(L(k.ring(x, y, DIAL_R - 2, DIAL_TOP, P, 64), { tone: "lo" }));
  const span = Math.PI * 1.5, from = -Math.PI * 0.75;      // −1 … +1 over 270°
  const tk = k.radialTicks(x, y, DIAL_R - 2.6, 20, 5, DIAL_TOP, [1, 2.2], P, from, span);
  out.push(L(tk.minor, { tone: "lo" }), L(tk.major, { tone: "mid" }));
  out.push(k.faceTextSvg(k.topMatrix([x, y + 6], DIAL_TOP, P, "x"), "ρ", { size: 3.2, tone: "mid", anchor: "middle" }));
  out.push(L(k.ring(x, y, 1.3, DIAL_TOP, P, 16), { tone: "mid" }));
  return out.join("");
}
const needleAt = (rho) => {
  const a = -Math.PI * 0.75 + (Math.max(-1, Math.min(1, rho)) + 1) / 2 * Math.PI * 1.5;
  const [x, y] = [120, 74];
  return k.lineOnTop([x - Math.sin(a) * 2.6, y + Math.cos(a) * 2.6], [x + Math.sin(a) * 9.6, y - Math.cos(a) * 9.6], 20.2, P);
};

// moving parts, built at rest (carriage at x = 0, collar at Z_REST, block at y = 0) and moved with translateAlong
function carriage() {
  const out = [`<path class="iso-halo" d="${k.haloOf(k.insetPlan(CAR, 3), CAR_Z, 0.1, P)}" style="filter:blur(4px)"/>`];
  for (const [x, y] of byDepth([[CAR.x + 5, RAILS[0]], [CAR.x + CAR.w - 5, RAILS[0]], [CAR.x + 5, RAILS[1]], [CAR.x + CAR.w - 5, RAILS[1]]]))
    out.push(S(k.cylinder(x, y, 3.2, 1, CAR_Z - 0.5, P, 20), { tone: "lo" }));          // bushings on the rails
  out.push(S(k.slabOf(CAR, CAR_Z, CAR_TOP - CAR_Z, P, 5, 0.6), { tone: "mid" }));
  out.push(D(k.corners(CAR, 3).map(([x, y]) => at([x, y, CAR_TOP])), { size: 0.4, tone: "lo" }));
  out.push(S(k.cylinder(MAST[0], MAST[1], 4.6, CAR_TOP, 3, P, 28), { tone: "mid" }));
  out.push(S(k.cylinder(MAST[0], MAST[1], 2.6, CAR_TOP + 3, MAST_TOP - CAR_TOP - 3, P, 24), { tone: "mid", crease: "none" }));
  out.push(S(k.cylinder(MAST[0], MAST[1], 3.4, MAST_TOP, 2, P, 24), { tone: "mid" }));
  const knob = [CAR.x + CAR.w + 3, CAR.y + 12];
  out.push(S(k.cylinder(knob[0], knob[1], 3, CAR_Z, 5, P, 20), { tone: "mid" }), L(k.knurl(knob[0], knob[1], 3, CAR_Z, CAR_Z + 5, 18, P), { tone: "lo" }));
  return out.join("");
}
function collar() {   // collar on the mast, the boom back to the wall, the nib that writes A
  const out = [];
  out.push(S(k.slabOf({ x: -2, y: WALL_FACE + 1.6, w: 4, d: MAST[1] - WALL_FACE - 6, r: 0.8 }, Z_REST - 1.5, 3, P, 3, 0.3), { tone: "mid" }));
  out.push(S(k.cylinder(0, WALL_FACE + 1.2, 1.2, Z_REST - 1.2, 2.4, P, 12), { tone: "hi" }));
  out.push(S(k.slabOf({ x: -5, y: MAST[1] - 5, w: 10, d: 10, r: 1.6 }, Z_REST - 5, 10, P, 4, 0.5), { tone: "mid" }));
  out.push(S(k.cylinder(6.5, MAST[1], 1.8, Z_REST - 1.8, 3.6, P, 16), { tone: "mid" }), L(k.knurl(6.5, MAST[1], 1.8, Z_REST - 1.8, Z_REST + 1.8, 12, P), { tone: "lo" }));
  return out.join("");
}
function block() {    // the block on the boom: it sits at (time, B, A), so it draws the joint path; its plumb line writes B
  return S(k.slabOf({ x: -4.5, y: -4.5, w: 9, d: 9, r: 1.4 }, Z_REST - 4, 8, P, 4, 0.5), { tone: "hi", lit: true });
}

const svg = k.figureSvg({
  width: WIDTH, height: HEIGHT,
  label: "A two-pen chart recorder. A carriage moves along a time rail. A collar on its mast rises and falls with series A, and its boom writes A on the back wall; a block on the boom slides in depth with series B and its plumb line writes B on the floor sheet. The block traces both at once: the joint path in the air. A dial reads the 60-day correlation of daily returns.",
  body: [
    base(), wall(),
    `<path data-part="trace-a" class="iso-line" data-tone="mid" d="" style="stroke-width:1.1"/>`,
    `<path data-part="trace-b" class="iso-line" data-tone="mid" d="" style="stroke-width:1.1"/>`,
    rails(), dial(),
    `<path data-part="needle" class="iso-line" data-tone="lit" data-free="start" d="${needleAt(0)}" style="stroke-width:1"/>`,
    `<path data-part="joint" class="iso-line" data-tone="lit" d="" style="stroke-width:1.3"/>`,
    // each trace starts on a pen-down dot, so no line begins in the air (anatomy: lines resolve)
    `<g data-part="starts">${["a", "b", "j"].map((n) => `<circle class="iso-wire-end" data-start="${n}" r="1.1"/>`).join("")}</g>`,
    `<g data-part="plumb">${k.lineSvg("", { tone: "mid", dashed: true })}<circle class="iso-wire-end" r="1.1"/></g>`,
    `<g data-part="carriage">${carriage()}</g>`,
    `<g data-part="collar">${collar()}</g>`,
    `<g data-part="block">${block()}</g>`,
  ],
});

const live = `
const P = ${JSON.stringify(P)};
const C = ${JSON.stringify({ X0, X1, Z0, Z1, B_BACK, B_FRONT, WALL_FACE, Z_REST, DIAL })};
const q = new URLSearchParams(location.search);
const SCHEMES = {
  petrol:   { page:"#F4F5F2", card:"#FCFDFA", paper:"#FCFDFA", text:"#435960", strong:"#0F262D", muted:"#435960" },
  green:    { page:"#EFE6D3", card:"#FAF5EA", paper:"#FAF5EA", text:"#45544B", strong:"#132920", muted:"#45544B" },
  navy:     { page:"#FAF6E9", card:"#FFFDF7", paper:"#FFFDF7", text:"#4F5869", strong:"#1B2A49", muted:"#4F5869" },
  black:    { page:"#FAF6E9", card:"#FFFDF7", paper:"#FFFDF7", text:"#52504A", strong:"#141414", muted:"#52504A" },
  sapphire: { page:"#0A0F1F", card:"#0F1A33", paper:"#0F1A33", face:"#142347", top:"#182B54", "shade-0":"#0C152B", "shade-1":"#0E1832", "shade-2":"#101C3A", "shade-3":"#122042", "lit-top":"#23468F", "lit-shade":"#1A3670", hi:"#DCE7FF", mid:"#6E9BFF", lo:"#365394", faint:"#213463", halo:"#050812", dot:"#E8EEFF", text:"#9AAAD0", strong:"#E8EEFF", muted:"#9AAAD0" },
  cognac:   { page:"#1A120D", card:"#2D1F16", paper:"#2D1F16", face:"#3A281D", top:"#442F22", "shade-0":"#221710", "shade-1":"#271B13", "shade-2":"#2B1E15", "shade-3":"#302117", "lit-top":"#6B4429", "lit-shade":"#54341F", hi:"#F7EFE7", mid:"#E08A52", lo:"#7D4E32", faint:"#4D3222", halo:"#0F0A07", dot:"#F2AE3D", text:"#C9B09B", strong:"#F7EFE7", muted:"#C9B09B" },
  emerald:  { page:"#06120D", card:"#0C1E16", paper:"#0C1E16", face:"#132D21", top:"#173628", "shade-0":"#081710", "shade-1":"#0A1B13", "shade-2":"#0C2017", "shade-3":"#0E241A", "lit-top":"#1C6B4A", "lit-shade":"#155238", hi:"#D8F5E9", mid:"#3EE6B0", lo:"#256E55", faint:"#174232", halo:"#030A07", dot:"#E8F7F1", text:"#95BDAE", strong:"#E8F7F1", muted:"#95BDAE" },
  ruby:     { page:"#0E0B0B", card:"#161111", paper:"#161111", face:"#221919", top:"#2B1F1F", "shade-0":"#110D0D", "shade-1":"#140F0F", "shade-2":"#181212", "shade-3":"#1C1515", "lit-top":"#8B1A1A", "lit-shade":"#691414", hi:"#F7DCDC", mid:"#E0625F", lo:"#7A3333", faint:"#472020", halo:"#080505", dot:"#FF5C67", text:"#C9ADAB", strong:"#F7EDEC", muted:"#C9ADAB" },
  amethyst: { page:"#0D0818", card:"#160D28", paper:"#160D28", face:"#22153D", top:"#2A1A4A", "shade-0":"#110A20", "shade-1":"#140C26", "shade-2":"#180E2E", "shade-3":"#1C1136", "lit-top":"#5B2A9E", "lit-shade":"#442078", hi:"#E9DDFC", mid:"#BD6BFF", lo:"#5E3E8C", faint:"#372357", halo:"#07040F", dot:"#F2EDFB", text:"#BCA9DB", strong:"#F2EDFB", muted:"#BCA9DB" },
  ocean:    { page:"#05080A", card:"#0A1215", paper:"#0A1215", face:"#101D22", top:"#14242A", "shade-0":"#070D0F", "shade-1":"#091013", "shade-2":"#0B1418", "shade-3":"#0D181C", "lit-top":"#2F7A70", "lit-shade":"#225C54", hi:"#D9F3F5", mid:"#7AD6C6", lo:"#346661", faint:"#1D3B3B", halo:"#020405", dot:"#2DE2FF", text:"#96B8BF", strong:"#E4EEF0", muted:"#96B8BF" }
};
const sc = SCHEMES[(q.get("scheme") || "").toLowerCase()];
if (sc) Object.entries(sc).forEach(([k, v]) => document.body.style.setProperty("--anatomy-" + k, v));
const A = (q.get("a") || "GOLD").toUpperCase(), B = (q.get("b") || "SILVER").toUpperCase(), N = Math.max(60, Math.min(1260, +q.get("n") || 252));
const BASE = q.get("data") || "../../data/bars/";
const stage = document.querySelector(".iso-stage"), svg = stage.querySelector("svg");
const $ = (p) => svg.querySelector('[data-part="' + p + '"]');
const parts = { a: $("trace-a"), b: $("trace-b"), j: $("joint"), car: $("carriage"), col: $("collar"), blk: $("block"), plumb: $("plumb"), needle: $("needle") };
const readout = document.querySelector("[data-readout]"), note = document.querySelector("[data-note]");
const still = matchMedia("(prefers-reduced-motion: reduce)");
const at = (p) => iso(p, P);
const path = (pts) => pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join("");
const needleAt = ${needleAt.toString().replace("k.lineOnTop", "lineOnTop")};
const sign = (v, d) => (v > 0 ? "+" : v < 0 ? "\\u2212" : "") + Math.abs(v).toFixed(d);
async function bars(sym) {   // final daily closes only (a row with final=0 is an intraday snapshot)
  const r = await fetch(BASE + encodeURIComponent(sym) + ".csv", { cache: "no-cache" });
  if (!r.ok) throw new Error("no bar file for " + sym);
  const [head, ...rows] = (await r.text()).trim().split(/\\r?\\n/);
  const h = head.split(","), di = h.indexOf("date"), ci = h.indexOf("close"), fi = h.indexOf("final");
  const m = new Map();
  for (const line of rows) { const c = line.split(","); const v = +c[ci]; if (fi >= 0 && c[fi] === "0") continue; if (v > 0) m.set(c[di].slice(0, 10), v); }
  return m;
}
function corr(x, y) {
  const n = x.length; if (n < 20) return null;
  const mx = x.reduce((s, v) => s + v, 0) / n, my = y.reduce((s, v) => s + v, 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) { const a = x[i] - mx, b = y[i] - my; sxy += a * b; sxx += a * a; syy += b * b; }
  return sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : null;
}
let D = null, t = 0, target = 0, frame = 0, last = 0, clock = 0, touring = true, visible = false, idle = 0;
async function load() {
  const [ma, mb] = await Promise.all([bars(A), bars(B)]);
  const dates = [...ma.keys()].filter((d) => mb.has(d)).sort();
  const use = dates.slice(-(N + 61));
  if (use.length < 80) throw new Error("fewer than 80 common sessions for " + A + " and " + B);
  const ra = [], rb = [];
  for (let i = 1; i < use.length; i++) { ra.push(Math.log(ma.get(use[i]) / ma.get(use[i - 1]))); rb.push(Math.log(mb.get(use[i]) / mb.get(use[i - 1]))); }
  const k0 = Math.max(0, use.length - N), days = use.slice(k0);
  const ca = days.map((d) => Math.log(ma.get(d) / ma.get(days[0])) * 100), cb = days.map((d) => Math.log(mb.get(d) / mb.get(days[0])) * 100);
  const roll = days.map((_, i) => { const e = k0 + i; return e >= 60 ? corr(ra.slice(e - 60, e), rb.slice(e - 60, e)) : null; });
  const all = corr(ra.slice(k0), rb.slice(k0));
  const lo = (v) => Math.min(...v), hi = (v) => Math.max(...v);
  const za = (v) => C.Z0 + (v - lo(ca)) / ((hi(ca) - lo(ca)) || 1) * (C.Z1 - C.Z0);
  const yb = (v) => C.B_FRONT - (v - lo(cb)) / ((hi(cb) - lo(cb)) || 1) * (C.B_FRONT - C.B_BACK);
  const xt = (i) => C.X0 + i / (days.length - 1) * (C.X1 - C.X0);
  D = { days, ca, cb, roll, all, pts: days.map((_, i) => [xt(i), yb(cb[i]), za(ca[i])]) };
  if (note) note.textContent = "Wall: " + A + " " + sign(lo(ca), 1) + "% to " + sign(hi(ca), 1) + "%. Floor: " + B + " " + sign(lo(cb), 1) + "% to " + sign(hi(cb), 1) + "% (log change since " + days[0] + "). Correlation of daily log returns over the " + days.length + " sessions: " + (all == null ? "—" : sign(all, 2)) + ". Dial: the last 60 sessions at the carriage's date.";
  stage.setAttribute("aria-valuemax", String(days.length - 1));
  t = target = still.matches ? days.length - 1 : 0;
  draw(); run();
}
function draw() {
  if (!D) return;
  const i = Math.max(0, Math.min(D.days.length - 1, Math.round(t))), upto = D.pts.slice(0, i + 1);
  const [x, y, z] = D.pts[i];
  parts.a.setAttribute("d", path(upto.map((p) => at([p[0], C.WALL_FACE + 0.6, p[2]]))));
  parts.b.setAttribute("d", path(upto.map((p) => at([p[0], p[1], 0.8]))));
  parts.j.setAttribute("d", path(upto.map(at)));
  const p0 = D.pts[0], s0 = { a: at([p0[0], C.WALL_FACE + 0.6, p0[2]]), b: at([p0[0], p0[1], 0.8]), j: at(p0) };
  svg.querySelectorAll("[data-start]").forEach((c) => { const q = s0[c.dataset.start]; c.setAttribute("cx", q[0].toFixed(1)); c.setAttribute("cy", q[1].toFixed(1)); });
  parts.car.setAttribute("transform", translateAlong(P, [x, 0, 0]));
  parts.col.setAttribute("transform", translateAlong(P, [x, 0, z - C.Z_REST]));
  parts.blk.setAttribute("transform", translateAlong(P, [x, y, z - C.Z_REST]));
  const top = at([x, y, z - 4]), foot = at([x, y, 0.8]);
  parts.plumb.firstElementChild.setAttribute("d", "M" + top[0].toFixed(1) + " " + top[1].toFixed(1) + "L" + foot[0].toFixed(1) + " " + foot[1].toFixed(1));
  parts.plumb.lastElementChild.setAttribute("cx", foot[0].toFixed(1)); parts.plumb.lastElementChild.setAttribute("cy", foot[1].toFixed(1));
  const r = D.roll[i];
  parts.needle.setAttribute("d", needleAt(r == null ? 0 : r));
  const text = D.days[i] + " · " + A + " " + sign(D.ca[i], 1) + "% · " + B + " " + sign(D.cb[i], 1) + "% · ρ60 " + (r == null ? "—" : sign(r, 2));
  if (readout.textContent !== text) readout.textContent = text;
  stage.setAttribute("aria-valuenow", String(i)); stage.setAttribute("aria-valuetext", text);
}
function tick(now) {
  const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60; last = now;
  const n = D.days.length - 1;
  if (touring) { clock += dt; const c = clock % 17; target = Math.min(n, c / 14 * n); }   // 14 s across, 3 s held
  t = still.matches ? target : t + (target - t) * (1 - Math.exp(-dt / 0.2));
  if (Math.abs(target - t) < 0.02) t = target;
  draw();
  frame = visible && (touring || t !== target) ? requestAnimationFrame(tick) : 0;
}
const run = () => { if (D && !frame && visible) { last = 0; frame = requestAnimationFrame(tick); } };
const steer = (next) => { touring = false; target = Math.max(0, Math.min(D.days.length - 1, next)); clearTimeout(idle); idle = setTimeout(() => { touring = !still.matches; clock = target / (D.days.length - 1) * 14; run(); }, 4000); run(); };
new IntersectionObserver((e) => { visible = e[e.length - 1].isIntersecting; if (visible) run(); }, { rootMargin: "120px 0px" }).observe(stage);
if (still.matches) touring = false;
stage.addEventListener("pointermove", (e) => { if (!D) return; const b = svg.getBoundingClientRect(); steer(Math.max(0, Math.min(1, (e.clientX - b.left - b.width * 0.12) / (b.width * 0.76))) * (D.days.length - 1)); });
stage.addEventListener("keydown", (e) => {
  if (!D) return; const n = D.days.length - 1; let to = null;
  if (e.key === "ArrowRight" || e.key === "ArrowUp") to = Math.round(target) + 5;
  if (e.key === "ArrowLeft" || e.key === "ArrowDown") to = Math.round(target) - 5;
  if (e.key === "Home") to = 0; if (e.key === "End") to = n;
  if (to === null) return; e.preventDefault(); steer(to);
});
load().catch((err) => { readout.textContent = "Not available: " + err.message; if (note) note.textContent = ""; });
`;

const DESK = theme === "light"
  ? ".iso[data-theme=\"light\"]{--anatomy-page:#F4F5F2;--anatomy-card:#FCFDFA;--anatomy-paper:#FCFDFA;--anatomy-text:#435960;--anatomy-strong:#0F262D;--anatomy-muted:#435960;--anatomy-mono:'IBM Plex Mono',ui-monospace,monospace}"
  : ".iso{--anatomy-page:#0A0F1F;--anatomy-card:#0F1A33;--anatomy-paper:#0F1A33;--anatomy-face:#142347;--anatomy-top:#182B54;--anatomy-shade-0:#0C152B;--anatomy-shade-1:#0E1832;--anatomy-shade-2:#101C3A;--anatomy-shade-3:#122042;--anatomy-lit-top:#23468F;--anatomy-lit-shade:#1A3670;--anatomy-hi:#DCE7FF;--anatomy-mid:#6E9BFF;--anatomy-lo:#365394;--anatomy-faint:#213463;--anatomy-halo:#050812;--anatomy-dot:#E8EEFF;--anatomy-text:#9AAAD0;--anatomy-strong:#E8EEFF;--anatomy-muted:#9AAAD0;--anatomy-mono:'IBM Plex Mono',ui-monospace,monospace}";
const body = k.plateHtml({
  fig: "Fig 1", title: "Two series, one path", hint: "Scrub with ← →",
  readout: "Loading the pair…",
  keys: [
    { mark: "lit", label: "The block and its path: both series at once" },
    { mark: "raised", label: "Wall: series A over time · floor: series B over time" },
  ],
  caption: "A two-pen chart recorder drawn from the desk's daily bars. Research, not a recommendation.",
  body: `<div class="iso-stage" tabindex="0" role="slider" aria-label="Two-pen recorder: arrow keys move through time" aria-valuemin="0" aria-valuemax="0" aria-valuenow="0">${svg}</div><p class="iso-caption" data-note style="margin:10px 0 0;font-size:12px"></p>`,
});
const page = k.pageHtml({ title: "Two series, one path", theme, body, script: kitScript() + live }).replace("</head>", `<style>${DESK}</style></head>`);
writeFileSync(join(HERE, theme === "light" ? "index-light.html" : "index.html"), page);
console.log("wrote", theme === "light" ? "index-light.html" : "index.html");
