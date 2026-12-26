/* ============================================================
   Blok Mawar — VIS-02 procedural surface textures
   ------------------------------------------------------------
   Deterministic seeded CanvasTexture factory + session cache.
   Every procedural colour texture is generated once, tagged
   sRGB (P-8) and its anisotropy is clamped to the renderer's
   actual capability. No external image assets are loaded.

   World-scale strategy (VIS-02C):
   - Every floor / wall / ceiling texture keeps repeat = (1, 1).
   - The geometry's box UVs are scaled to world metres divided
     by that texture family's period (see FLOOR_FAMILIES and
     applyBoxWorldUV). Different rooms and different families
     therefore keep a consistent physical tile size.
   - Shared textures are never mutated per room or per mode.
   ============================================================ */

import * as THREE from "three";

/* ---------- renderer capability / P-8 diagnostic flags ---------- */
let MAX_ANISO = 1;
let SRGB_ENABLED = true;

export function setMaxAnisotropy(v) {
  MAX_ANISO = Math.max(1, Math.min(8, Number(v) || 1));
}

export function setSrgbEnabled(on) {
  SRGB_ENABLED = on !== false;
}

export function isSrgbEnabled() {
  return SRGB_ENABLED;
}

/* ---------- deterministic seeded PRNG (mulberry32) ---------- */
function rng(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/* ---------- world-scale periods (metres per texture period) ---------- */
export const PAVER_PERIOD = 2.4; // 2 x 1.2 m orbit paver tiles
export const WALL_PERIOD = 2.0;
export const CEILING_PERIOD = 1.2; // 2 x 0.6 m lay-in panels
export const OUTDOOR_PERIOD = 15.5;

/* Floor finish families. `period` is the physical size of one full
   canvas repetition in metres; the 2x2 canvas cells are half of it. */
export const FLOOR_FAMILIES = {
  vinyl: {
    label: "Neutral grey-beige vinyl",
    period: 1.2, // 0.6 m welded vinyl tiles
    tile: 0.6,
    roughness: 0.55,
    metalness: 0.04,
    envMapIntensity: 0.35,
  },
  carpet: {
    label: "Matte carpet tile",
    period: 1.0, // 0.5 m carpet tiles
    tile: 0.5,
    roughness: 0.96,
    metalness: 0.0,
    envMapIntensity: 0.3,
  },
  polished: {
    label: "Restrained polished porcelain",
    period: 2.4, // 1.2 m large-format slabs
    tile: 1.2,
    roughness: 0.26,
    metalness: 0.08,
    envMapIntensity: 0.8,
  },
  terrazzo: {
    label: "Neutral terrazzo",
    period: 1.6, // 0.8 m pattern
    tile: 0.8,
    roughness: 0.62,
    metalness: 0.04,
    envMapIntensity: 0.35,
  },
  tech: {
    label: "Raised technical access floor",
    period: 1.2, // 0.6 m panels
    tile: 0.6,
    roughness: 0.48,
    metalness: 0.2,
    envMapIntensity: 0.4,
  },
  wood: {
    label: "Restrained timber planks",
    period: 1.0, // 0.25 m plank rows
    tile: 0.25,
    roughness: 0.55,
    metalness: 0.03,
    envMapIntensity: 0.35,
  },
};

/* ---------- stats (for tests + evidence) ---------- */
const TEX_STATS = {};
let TOTAL_GEN_MS = 0;

function record(key, t0, w, h, cs) {
  const ms = +(performance.now() - t0).toFixed(2);
  TOTAL_GEN_MS += ms;
  TEX_STATS[key] = {
    genCount: (TEX_STATS[key] ? TEX_STATS[key].genCount : 0) + 1,
    genMs: ms,
    size: [w, h],
    colorSpace: cs === undefined ? null : cs,
  };
}

export function textureStats() {
  return JSON.parse(JSON.stringify(TEX_STATS));
}

export function textureTotalMs() {
  return +TOTAL_GEN_MS.toFixed(2);
}

function finishCanvasTexture(c, key, t0, opts) {
  opts = opts || {};
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = opts.clamp
    ? THREE.ClampToEdgeWrapping
    : THREE.RepeatWrapping;
  if (opts.repeat) t.repeat.set(opts.repeat[0], opts.repeat[1]);
  else t.repeat.set(1, 1);
  t.anisotropy = opts.clamp ? 1 : MAX_ANISO;
  if (SRGB_ENABLED) t.colorSpace = THREE.SRGBColorSpace;
  t.needsUpdate = true;
  record(key, t0, c.width, c.height, SRGB_ENABLED ? "srgb" : "");
  return t;
}

/* ============================================================
   Floor texture recipes (deterministic)
   ============================================================ */

function makePaverTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  const rnd = rng(101);
  g.fillStyle = "#f2f5fa";
  g.fillRect(0, 0, 256, 256);
  for (let ty = 0; ty < 2; ty++) {
    for (let tx = 0; tx < 2; tx++) {
      const v = 226 + rnd() * 26;
      g.fillStyle =
        "rgb(" + (v | 0) + "," + ((v + 5) | 0) + "," + ((v + 12) | 0) + ")";
      g.fillRect(tx * 128, ty * 128, 128, 128);
    }
  }
  g.strokeStyle = "rgba(108,126,152,0.85)";
  g.lineWidth = 4;
  for (let i = 0; i <= 2; i++) {
    g.beginPath();
    g.moveTo(i * 128, 0);
    g.lineTo(i * 128, 256);
    g.stroke();
    g.beginPath();
    g.moveTo(0, i * 128);
    g.lineTo(256, i * 128);
    g.stroke();
  }
  for (let i = 0; i < 900; i++) {
    const x = rnd() * 256,
      y = rnd() * 256;
    const r = 1 + rnd() * 3;
    g.fillStyle = "rgba(120,140,170," + (rnd() * 0.16).toFixed(3) + ")";
    g.beginPath();
    g.arc(x, y, r, 0, 6.284);
    g.fill();
    g.fillStyle = "rgba(255,255,255," + (rnd() * 0.18).toFixed(3) + ")";
    g.beginPath();
    g.arc(x + 1, y + 1, r, 0, 6.284);
    g.fill();
  }
  return finishCanvasTexture(c, "paver", t0);
}

function makeVinylTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 512;
  const g = c.getContext("2d");
  const rnd = rng(1101);
  g.fillStyle = "#c3c4be";
  g.fillRect(0, 0, 512, 512);
  /* subtle per-tile tonal variation (2x2 tiles = 0.6 m each) */
  for (let ty = 0; ty < 2; ty++) {
    for (let tx = 0; tx < 2; tx++) {
      const d = (rnd() - 0.5) * 8;
      g.fillStyle =
        "rgba(" +
        ((195 + d) | 0) +
        "," +
        ((196 + d) | 0) +
        "," +
        ((190 + d) | 0) +
        ",0.55)";
      g.fillRect(tx * 256, ty * 256, 256, 256);
    }
  }
  /* welded seams */
  g.strokeStyle = "rgba(96,98,96,0.5)";
  g.lineWidth = 2;
  for (let i = 0; i <= 2; i++) {
    g.beginPath();
    g.moveTo(i * 256, 0);
    g.lineTo(i * 256, 512);
    g.stroke();
    g.beginPath();
    g.moveTo(0, i * 256);
    g.lineTo(512, i * 256);
    g.stroke();
  }
  /* soft emboss / scuff strokes */
  for (let i = 0; i < 260; i++) {
    const x = rnd() * 512,
      y = rnd() * 512;
    const len = 6 + rnd() * 16;
    const horiz = rnd() < 0.5;
    g.strokeStyle =
      (rnd() < 0.5 ? "rgba(255,255,255," : "rgba(92,95,92,") +
      (0.03 + rnd() * 0.05).toFixed(3) +
      ")";
    g.lineWidth = 1;
    g.beginPath();
    g.moveTo(x, y);
    if (horiz) g.lineTo(x + len, y + (rnd() - 0.5) * 2);
    else g.lineTo(x + (rnd() - 0.5) * 2, y + len);
    g.stroke();
  }
  /* fine speckle */
  for (let i = 0; i < 700; i++) {
    const x = rnd() * 512,
      y = rnd() * 512;
    g.fillStyle = "rgba(82,84,82," + (0.04 + rnd() * 0.08).toFixed(3) + ")";
    g.fillRect(x, y, 1 + rnd() * 2, 1 + rnd() * 2);
  }
  for (let i = 0; i < 350; i++) {
    const x = rnd() * 512,
      y = rnd() * 512;
    g.fillStyle = "rgba(255,255,255," + (0.05 + rnd() * 0.09).toFixed(3) + ")";
    g.fillRect(x, y, 1 + rnd() * 2, 1 + rnd() * 2);
  }
  return finishCanvasTexture(c, "floor:vinyl", t0);
}

function makeCarpetTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 512;
  const g = c.getContext("2d");
  const rnd = rng(2202);
  g.fillStyle = "#c9ccd0";
  g.fillRect(0, 0, 512, 512);
  for (let ty = 0; ty < 2; ty++) {
    for (let tx = 0; tx < 2; tx++) {
      const d = (rnd() - 0.5) * 10;
      g.fillStyle =
        "rgba(" +
        ((201 + d) | 0) +
        "," +
        ((204 + d) | 0) +
        "," +
        ((208 + d) | 0) +
        ",0.5)";
      g.fillRect(tx * 256, ty * 256, 256, 256);
    }
  }
  /* carpet pile strokes at 45 / 135 degrees */
  for (let i = 0; i < 1500; i++) {
    const x = rnd() * 512,
      y = rnd() * 512;
    const len = 2 + rnd() * 5;
    const diag = rnd() < 0.5 ? 1 : -1;
    g.strokeStyle =
      (rnd() < 0.5 ? "rgba(255,255,255," : "rgba(108,114,122,") +
      (0.05 + rnd() * 0.08).toFixed(3) +
      ")";
    g.lineWidth = 1;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x + len, y + len * diag);
    g.stroke();
  }
  g.strokeStyle = "rgba(110,115,122,0.28)";
  g.lineWidth = 1.5;
  for (let i = 0; i <= 2; i++) {
    g.beginPath();
    g.moveTo(i * 256, 0);
    g.lineTo(i * 256, 512);
    g.stroke();
    g.beginPath();
    g.moveTo(0, i * 256);
    g.lineTo(512, i * 256);
    g.stroke();
  }
  return finishCanvasTexture(c, "floor:carpet", t0);
}

function makePolishedTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 512;
  const g = c.getContext("2d");
  const rnd = rng(3303);
  g.fillStyle = "#d9d4c7";
  g.fillRect(0, 0, 512, 512);
  for (let ty = 0; ty < 2; ty++) {
    for (let tx = 0; tx < 2; tx++) {
      const d = (rnd() - 0.5) * 8;
      g.fillStyle =
        "rgba(" +
        ((217 + d) | 0) +
        "," +
        ((212 + d) | 0) +
        "," +
        ((199 + d) | 0) +
        ",0.55)";
      g.fillRect(tx * 256, ty * 256, 256, 256);
    }
  }
  /* quiet diagonal sheen bands */
  g.save();
  g.globalAlpha = 0.05;
  g.fillStyle = "#ffffff";
  for (let i = 0; i < 5; i++) {
    const x = rnd() * 512;
    g.beginPath();
    g.moveTo(x, 0);
    g.lineTo(x + 70, 0);
    g.lineTo(x - 110, 512);
    g.lineTo(x - 180, 512);
    g.closePath();
    g.fill();
  }
  g.restore();
  /* six restrained stone veins */
  g.lineWidth = 1.4;
  for (let i = 0; i < 6; i++) {
    g.strokeStyle = "rgba(150,142,128," + (0.1 + rnd() * 0.1).toFixed(3) + ")";
    const y0 = rnd() * 512;
    const y1 = y0 + (rnd() - 0.5) * 140;
    const y2 = y0 + (rnd() - 0.5) * 120;
    g.beginPath();
    g.moveTo(-10, y0);
    g.bezierCurveTo(160, y0 + (y1 - y0) * 0.4, 340, y2, 522, y1);
    g.stroke();
  }
  /* grout joints */
  g.strokeStyle = "rgba(150,148,142,0.55)";
  g.lineWidth = 3;
  for (let i = 0; i <= 2; i++) {
    g.beginPath();
    g.moveTo(i * 256, 0);
    g.lineTo(i * 256, 512);
    g.stroke();
    g.beginPath();
    g.moveTo(0, i * 256);
    g.lineTo(512, i * 256);
    g.stroke();
  }
  return finishCanvasTexture(c, "floor:polished", t0);
}

function makeTerrazzoTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 512;
  const g = c.getContext("2d");
  const rnd = rng(4404);
  g.fillStyle = "#cfc9bd";
  g.fillRect(0, 0, 512, 512);
  const chips = [
    "rgba(245,243,238,0.75)",
    "rgba(150,150,148,0.7)",
    "rgba(190,165,130,0.7)",
    "rgba(90,86,80,0.65)",
  ];
  for (let i = 0; i < 850; i++) {
    const pick = rnd();
    const ci = pick < 0.45 ? 0 : pick < 0.75 ? 1 : pick < 0.93 ? 2 : 3;
    g.fillStyle = chips[ci];
    const x = rnd() * 512,
      y = rnd() * 512;
    const r = 1.4 + rnd() * 3.4;
    const sides = 4 + ((rnd() * 4) | 0);
    g.beginPath();
    for (let s = 0; s < sides; s++) {
      const a = (s / sides) * 6.284 + rnd() * 0.5;
      const rr = r * (0.65 + rnd() * 0.55);
      const px = x + Math.cos(a) * rr,
        py = y + Math.sin(a) * rr;
      if (s === 0) g.moveTo(px, py);
      else g.lineTo(px, py);
    }
    g.closePath();
    g.fill();
  }
  for (let i = 0; i < 150; i++) {
    g.fillStyle = chips[(rnd() * 4) | 0];
    g.beginPath();
    g.arc(rnd() * 512, rnd() * 512, 0.6 + rnd() * 1.2, 0, 6.284);
    g.fill();
  }
  /* brass divider strips at the 0.8 m pattern edges */
  g.strokeStyle = "#a89a78";
  g.lineWidth = 3;
  g.globalAlpha = 0.75;
  for (let i = 0; i <= 2; i++) {
    g.beginPath();
    g.moveTo(i * 256, 0);
    g.lineTo(i * 256, 512);
    g.stroke();
    g.beginPath();
    g.moveTo(0, i * 256);
    g.lineTo(512, i * 256);
    g.stroke();
  }
  g.globalAlpha = 1;
  return finishCanvasTexture(c, "floor:terrazzo", t0);
}

function makeTechTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  const rnd = rng(5505);
  g.fillStyle = "#6a7078";
  g.fillRect(0, 0, 256, 256);
  for (let ty = 0; ty < 2; ty++) {
    for (let tx = 0; tx < 2; tx++) {
      const d = (rnd() - 0.5) * 9;
      g.fillStyle =
        "rgba(" +
        ((106 + d) | 0) +
        "," +
        ((112 + d) | 0) +
        "," +
        ((120 + d) | 0) +
        ",0.55)";
      g.fillRect(tx * 128, ty * 128, 128, 128);
    }
  }
  /* panel seams */
  g.strokeStyle = "rgba(40,44,50,0.85)";
  g.lineWidth = 2;
  for (let i = 0; i <= 2; i++) {
    g.beginPath();
    g.moveTo(i * 128, 0);
    g.lineTo(i * 128, 256);
    g.stroke();
    g.beginPath();
    g.moveTo(0, i * 128);
    g.lineTo(256, i * 128);
    g.stroke();
  }
  /* corner screws (one per panel corner, inset) */
  for (let py = 0; py < 2; py++) {
    for (let px = 0; px < 2; px++) {
      const cx = px * 128;
      const cy = py * 128;
      [
        [10, 10],
        [118, 10],
        [10, 118],
        [118, 118],
      ].forEach(function (p) {
        g.fillStyle = "rgba(38,42,48,0.8)";
        g.beginPath();
        g.arc(cx + p[0] + 1, cy + p[1] + 1, 3.1, 0, 6.284);
        g.fill();
        g.fillStyle = "rgba(176,182,190,0.9)";
        g.beginPath();
        g.arc(cx + p[0], cy + p[1], 2.6, 0, 6.284);
        g.fill();
        g.fillStyle = "rgba(58,62,68,0.85)";
        g.fillRect(cx + p[0] - 1.4, cy + p[1] - 0.4, 2.8, 0.8);
      });
    }
  }
  /* brushed metal strokes */
  for (let i = 0; i < 140; i++) {
    const x = rnd() * 256,
      y = rnd() * 256;
    const len = 5 + rnd() * 16;
    g.strokeStyle =
      (rnd() < 0.5 ? "rgba(255,255,255," : "rgba(30,34,40,") +
      (0.02 + rnd() * 0.04).toFixed(3) +
      ")";
    g.lineWidth = 1;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x + len, y);
    g.stroke();
  }
  return finishCanvasTexture(c, "floor:tech", t0);
}

function makeWoodTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  const rnd = rng(6606);
  g.fillStyle = "#d9c8ae";
  g.fillRect(0, 0, 256, 256);
  /* 4 plank rows per 1 m period (0.25 m planks) */
  const plankH = 64;
  for (let p = 0; p < 4; p++) {
    const d = (rnd() - 0.5) * 14;
    g.fillStyle =
      "rgba(" +
      ((217 + d) | 0) +
      "," +
      ((200 + d) | 0) +
      "," +
      ((174 + d) | 0) +
      ",0.55)";
    g.fillRect(0, p * plankH, 256, plankH);
    /* subtle grain lines inside the plank */
    for (let i = 0; i < 14; i++) {
      const y0 = p * plankH + 4 + rnd() * (plankH - 8);
      const amp = 1 + rnd() * 2.4;
      const phase = rnd() * 6.284;
      g.strokeStyle =
        "rgba(122,98,68," + (0.07 + rnd() * 0.09).toFixed(3) + ")";
      g.lineWidth = 0.8 + rnd() * 0.8;
      g.beginPath();
      for (let x = 0; x <= 256; x += 8) {
        const y =
          y0 + Math.sin((x / 256) * 6.284 * (1 + (i % 2)) + phase) * amp;
        if (x === 0) g.moveTo(x, y);
        else g.lineTo(x, y);
      }
      g.stroke();
    }
    /* occasional knot */
    if (rnd() < 0.55) {
      const kx = rnd() * 256,
        ky = p * plankH + 16 + rnd() * (plankH - 32);
      g.strokeStyle = "rgba(112,88,60,0.18)";
      g.lineWidth = 1;
      for (let r = 2; r <= 6; r += 2) {
        g.beginPath();
        g.ellipse(kx, ky, r * 1.6, r, 0, 0, 6.284);
        g.stroke();
      }
    }
  }
  /* plank seams */
  g.strokeStyle = "rgba(112,92,66,0.42)";
  g.lineWidth = 1.5;
  for (let p = 0; p <= 4; p++) {
    g.beginPath();
    g.moveTo(0, p * plankH);
    g.lineTo(256, p * plankH);
    g.stroke();
  }
  return finishCanvasTexture(c, "floor:wood", t0);
}

/* ============================================================
   Wall / ceiling / fallback / outdoor / murals
   ============================================================ */

function makeWallTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  const rnd = rng(7707);
  g.fillStyle = "#ede8dc";
  g.fillRect(0, 0, 256, 256);
  /* very subtle mottling — kept below ~4.5% amplitude so the orbit
     plan view still reads as a clean diagram */
  for (let i = 0; i < 36; i++) {
    const x = rnd() * 256,
      y = rnd() * 256,
      r = 18 + rnd() * 46;
    const rg = g.createRadialGradient(x, y, 0, x, y, r);
    const light = rnd() < 0.5;
    rg.addColorStop(
      0,
      light ? "rgba(255,253,247,0.18)" : "rgba(150,142,128,0.12)",
    );
    rg.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = rg;
    g.fillRect(x - r, y - r, r * 2, r * 2);
  }
  /* fine paint / plaster grain */
  for (let i = 0; i < 1400; i++) {
    const x = rnd() * 256,
      y = rnd() * 256;
    g.fillStyle =
      (rnd() < 0.5 ? "rgba(255,255,255," : "rgba(120,114,102,") +
      (0.015 + rnd() * 0.03).toFixed(3) +
      ")";
    g.fillRect(x, y, 1 + rnd() * 2, 1 + rnd() * 2);
  }
  /* faint horizontal trowel strokes */
  for (let i = 0; i < 90; i++) {
    const x = rnd() * 256,
      y = rnd() * 256;
    const len = 12 + rnd() * 40;
    g.strokeStyle =
      (rnd() < 0.5 ? "rgba(255,255,255," : "rgba(140,134,122,") +
      (0.015 + rnd() * 0.02).toFixed(3) +
      ")";
    g.lineWidth = 1;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x + len, y + (rnd() - 0.5) * 3);
    g.stroke();
  }
  return finishCanvasTexture(c, "wall", t0);
}

function makeCeilingTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  const rnd = rng(8808);
  g.fillStyle = "#efede6";
  g.fillRect(0, 0, 256, 256);
  /* 2x2 lay-in panels = 0.6 m each */
  for (let ty = 0; ty < 2; ty++) {
    for (let tx = 0; tx < 2; tx++) {
      const d = (rnd() - 0.5) * 6;
      g.fillStyle =
        "rgba(" +
        ((239 + d) | 0) +
        "," +
        ((237 + d) | 0) +
        "," +
        ((230 + d) | 0) +
        ",0.5)";
      g.fillRect(tx * 128, ty * 128, 128, 128);
    }
  }
  /* acoustic fissure strokes / pin-holes */
  for (let i = 0; i < 950; i++) {
    const x = rnd() * 256,
      y = rnd() * 256;
    g.fillStyle = "rgba(128,126,118," + (0.03 + rnd() * 0.05).toFixed(3) + ")";
    g.fillRect(x, y, 1 + rnd() * 2, 1 + rnd() * 1.5);
  }
  /* T-grid */
  g.strokeStyle = "rgba(150,155,160,0.55)";
  g.lineWidth = 3;
  for (let i = 0; i <= 2; i++) {
    g.beginPath();
    g.moveTo(i * 128, 0);
    g.lineTo(i * 128, 256);
    g.stroke();
    g.beginPath();
    g.moveTo(0, i * 128);
    g.lineTo(256, i * 128);
    g.stroke();
  }
  return finishCanvasTexture(c, "ceiling", t0);
}

function makeFallbackTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 4;
  const g = c.getContext("2d");
  g.fillStyle = "#ffffff";
  g.fillRect(0, 0, 4, 4);
  return finishCanvasTexture(c, "fallback", t0);
}

function makeOutdoorGroundTexture() {
  const t0 = performance.now();
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  const rnd = rng(9909);
  g.fillStyle = "#8f9987";
  g.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 400; i++) {
    g.fillStyle =
      "rgba(" +
      ((108 + rnd() * 46) | 0) +
      "," +
      ((124 + rnd() * 42) | 0) +
      "," +
      ((98 + rnd() * 38) | 0) +
      ",0.42)";
    g.beginPath();
    g.arc(rnd() * 256, rnd() * 256, 6 + rnd() * 22, 0, 6.284);
    g.fill();
  }
  return finishCanvasTexture(c, "outdoorGround", t0, { repeat: [40, 40] });
}

function makeMuralTexture(seed) {
  const t0 = performance.now();
  const W = 512,
    H = 256;
  const c = document.createElement("canvas");
  c.width = W;
  c.height = H;
  const g = c.getContext("2d");
  const palettes = [
    ["#2f7fe0", "#f2b134", "#e0562f", "#2f9e63", "#7c5cd6"],
    ["#e0562f", "#2f9e63", "#2f7fe0", "#f2b134", "#d64d7c"],
    ["#7c5cd6", "#2f9e63", "#f2b134", "#2f7fe0", "#e0562f"],
  ];
  const pal = palettes[seed % palettes.length];
  const rnd = (n) => {
    const x = Math.sin(seed * 97.13 + n * 41.7) * 43758.5453;
    return x - Math.floor(x);
  };
  g.fillStyle = "#f4f1ea";
  g.fillRect(0, 0, W, H);
  for (let i = 0; i < 4; i++) {
    g.fillStyle = pal[i % pal.length];
    g.beginPath();
    g.arc(rnd(i) * W, rnd(i + 9) * H, 42 + rnd(i + 3) * 66, 0, 6.284);
    g.fill();
  }
  g.lineWidth = 26;
  for (let i = 0; i < 4; i++) {
    g.strokeStyle = pal[(i + 2) % pal.length];
    const y0 = rnd(i + 21) * H;
    g.beginPath();
    g.moveTo(-20, y0);
    g.lineTo(W + 20, y0 - 60 - rnd(i + 5) * 90);
    g.stroke();
  }
  for (let i = 0; i < 3; i++) {
    g.fillStyle = pal[(i + 4) % pal.length];
    const x = rnd(i + 31) * W,
      y = rnd(i + 41) * H,
      r = 34 + rnd(i + 51) * 40;
    g.beginPath();
    g.moveTo(x, y - r);
    g.lineTo(x + r, y + r);
    g.lineTo(x - r, y + r);
    g.closePath();
    g.fill();
  }
  g.lineWidth = 5;
  g.strokeStyle = "#2b3646";
  for (let i = 0; i < 3; i++) {
    g.beginPath();
    g.arc(rnd(i + 61) * W, rnd(i + 71) * H, 28 + rnd(i + 81) * 30, 0, 6.284);
    g.stroke();
  }
  return finishCanvasTexture(c, "mural:" + seed, t0, { clamp: true });
}

/* ============================================================
   VIS-02D screen / display content (abstract, no data fabrication)
   ============================================================ */

const SCREEN_KEYS = ["screenOffice", "screenLab", "boardDash", "boardSlide"];

function screenOfficeCanvas() {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 144;
  const g = c.getContext("2d");
  const rnd = rng(1201);
  /* desktop backdrop */
  g.fillStyle = "#18222f";
  g.fillRect(0, 0, 256, 144);
  /* document window */
  g.fillStyle = "#eef1f4";
  g.fillRect(12, 16, 132, 104);
  g.fillStyle = "#5a8fca";
  g.fillRect(12, 16, 132, 12);
  g.fillStyle = "#c9ced6";
  for (let i = 0; i < 7; i++) {
    const w = 86 + rnd() * 30;
    g.fillRect(22 + (i % 3 === 0 ? 10 : 0), 38 + i * 11, w, 4);
  }
  g.fillStyle = "#9aa3ae";
  g.fillRect(22, 38 + 7 * 11 + 2, 52, 4);
  /* spreadsheet-like window (shapes only, no numbers/text) */
  g.fillStyle = "#f4f6f8";
  g.fillRect(152, 16, 94, 104);
  g.fillStyle = "#6aa89a";
  g.fillRect(152, 16, 94, 12);
  const cellCols = ["#dce7f2", "#dceee6", "#f3ead8", "#e5e1f0"];
  for (let r = 0; r < 6; r++) {
    for (let col = 0; col < 4; col++) {
      g.fillStyle = cellCols[(r + col) % cellCols.length];
      g.globalAlpha = 0.7 + rnd() * 0.25;
      g.fillRect(157 + col * 21, 34 + r * 13, 17, 9);
    }
  }
  g.globalAlpha = 1;
  /* taskbar with abstract app icons */
  g.fillStyle = "#111923";
  g.fillRect(0, 128, 256, 16);
  const icons = ["#5a8fca", "#6aa89a", "#d8b46a", "#8b7fbf", "#d98c7a"];
  icons.forEach(function (col, i) {
    g.fillStyle = col;
    g.fillRect(16 + i * 20, 132, 9, 9);
  });
  g.fillStyle = "#8fa0b4";
  g.fillRect(232, 134, 14, 4);
  return c;
}

function screenLabCanvas() {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 144;
  const g = c.getContext("2d");
  const rnd = rng(1202);
  /* dark editor / terminal backdrop */
  g.fillStyle = "#0f151d";
  g.fillRect(0, 0, 256, 144);
  g.fillStyle = "#1a2431";
  g.fillRect(0, 0, 256, 13);
  ["#c9a65a", "#6aa89a", "#5a8fca"].forEach(function (col, i) {
    g.fillStyle = col;
    g.beginPath();
    g.arc(10 + i * 10, 6.5, 2.6, 0, 6.284);
    g.fill();
  });
  /* file-tree sidebar (bars, no labels) */
  g.fillStyle = "#131c27";
  g.fillRect(0, 13, 46, 131);
  for (let i = 0; i < 11; i++) {
    g.fillStyle = i === 2 ? "#3f6b9e" : "#2a3748";
    g.fillRect(6 + (i % 3) * 5, 22 + i * 10, 26 - (i % 3) * 5, 4);
  }
  /* code lines: syntax-tinted abstract bars (no readable text) */
  const palette = [
    "#4fa3a5",
    "#5a8fca",
    "#c9a65a",
    "#8b7fbf",
    "#7a8796",
    "#6aa89a",
  ];
  let y = 22;
  for (let line = 0; line < 9; line++) {
    const indent = (line % 4) * 8;
    let x = 54 + indent;
    const parts = 1 + ((rnd() * 3) | 0);
    for (let p = 0; p < parts && x < 240; p++) {
      const w = 10 + rnd() * 34;
      g.fillStyle = palette[(line + p) % palette.length];
      g.globalAlpha = 0.72 + rnd() * 0.22;
      g.fillRect(x, y, Math.min(w, 244 - x), 4);
      x += w + 5;
    }
    y += 11;
  }
  g.globalAlpha = 1;
  /* bottom terminal strip */
  g.fillStyle = "#0a1017";
  g.fillRect(46, 112, 210, 32);
  g.fillStyle = "#4fa3a5";
  g.fillRect(54, 120, 8, 4);
  g.fillStyle = "#8fa0b4";
  g.fillRect(66, 120, 54, 4);
  g.fillStyle = "#c9a65a";
  g.fillRect(54, 130, 96, 4);
  g.fillStyle = "#5a8fca";
  g.fillRect(54, 138, 38, 3);
  return c;
}

function boardDashCanvas() {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 200;
  const g = c.getContext("2d");
  const rnd = rng(1203);
  g.fillStyle = "#0b121c";
  g.fillRect(0, 0, 512, 200);
  /* 2 x 2 abstract operational panels — charts, gauges and bars only,
     no text, digits, addresses or fabricated metrics */
  const panels = [
    [8, 8, 242, 88],
    [262, 8, 242, 88],
    [8, 104, 242, 88],
    [262, 104, 242, 88],
  ];
  panels.forEach(function (p, idx) {
    g.fillStyle = "#101a28";
    g.fillRect(p[0], p[1], p[2], p[3]);
    g.strokeStyle = "#243247";
    g.lineWidth = 1;
    g.strokeRect(p[0] + 0.5, p[1] + 0.5, p[2] - 1, p[3] - 1);
    g.fillStyle = "#2c3d55";
    g.fillRect(p[0] + 10, p[1] + 10, 38 + idx * 6, 4);
    const x0 = p[0] + 12,
      y0 = p[1] + 24,
      w = p[2] - 24,
      h = p[3] - 36;
    if (idx === 0) {
      /* polyline chart */
      g.strokeStyle = "#243247";
      for (let k = 0; k <= 3; k++) {
        g.beginPath();
        g.moveTo(x0, y0 + (h / 3) * k);
        g.lineTo(x0 + w, y0 + (h / 3) * k);
        g.stroke();
      }
      g.strokeStyle = "#5a9bd8";
      g.lineWidth = 2;
      g.beginPath();
      let py = y0 + h * 0.65;
      for (let k = 0; k <= 12; k++) {
        const px = x0 + (w / 12) * k;
        py += (rnd() - 0.55) * h * 0.28;
        py = Math.max(y0 + 3, Math.min(y0 + h - 3, py));
        if (k === 0) g.moveTo(px, py);
        else g.lineTo(px, py);
      }
      g.stroke();
    } else if (idx === 1) {
      /* vertical bars */
      for (let k = 0; k < 9; k++) {
        const bh = h * (0.25 + rnd() * 0.7);
        g.fillStyle = k % 3 === 0 ? "#6aa89a" : "#4fae9a";
        g.globalAlpha = 0.75 + rnd() * 0.2;
        g.fillRect(x0 + k * (w / 9), y0 + h - bh, (w / 9) * 0.62, bh);
      }
      g.globalAlpha = 1;
    } else if (idx === 2) {
      /* gauge arc + needle shape */
      const cx = x0 + w / 2,
        cy = y0 + h - 6,
        r = Math.min(w * 0.36, h * 0.92);
      g.strokeStyle = "#243247";
      g.lineWidth = 8;
      g.beginPath();
      g.arc(cx, cy, r, Math.PI, 0);
      g.stroke();
      g.strokeStyle = "#d8b46a";
      g.lineWidth = 8;
      g.beginPath();
      g.arc(cx, cy, r, Math.PI, Math.PI * 0.38);
      g.stroke();
      g.strokeStyle = "#5a9bd8";
      g.lineWidth = 2;
      g.beginPath();
      g.moveTo(cx, cy);
      g.lineTo(cx + r * 0.55, cy - r * 0.5);
      g.stroke();
      g.fillStyle = "#dce7f2";
      g.beginPath();
      g.arc(cx, cy, 3.5, 0, 6.284);
      g.fill();
    } else {
      /* sparkline + small bars (stacked) */
      g.strokeStyle = "#8b7fbf";
      g.lineWidth = 2;
      g.beginPath();
      let py2 = y0 + h * 0.35;
      for (let k = 0; k <= 10; k++) {
        const px = x0 + (w / 10) * k;
        py2 += (rnd() - 0.5) * h * 0.22;
        py2 = Math.max(y0 + 3, Math.min(y0 + h - 3, py2));
        if (k === 0) g.moveTo(px, py2);
        else g.lineTo(px, py2);
      }
      g.stroke();
      for (let k = 0; k < 6; k++) {
        g.fillStyle = "#3d5b82";
        g.fillRect(x0 + k * (w / 6), y0 + h - 5, (w / 6) * 0.55, 5);
      }
    }
  });
  return c;
}

let SLIDE_TITLE = "Seminar Room";
export function setSlideTitle(name) {
  if (name && typeof name === "string") SLIDE_TITLE = name;
}

function boardSlideCanvas(title) {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 200;
  const g = c.getContext("2d");
  /* simple presentation title slide — approved room name from data.js,
     no fabricated facts, logos or metrics */
  g.fillStyle = "#f4f7fb";
  g.fillRect(0, 0, 512, 200);
  g.fillStyle = "#2f7fe0";
  g.fillRect(0, 0, 14, 200);
  g.fillStyle = "#e3ebf5";
  g.fillRect(54, 132, 250, 6);
  g.fillStyle = "#2f7fe0";
  g.fillRect(54, 124, 74, 8);
  g.fillStyle = "#1f2d3d";
  g.font = 'bold 44px "Segoe UI", Arial, sans-serif';
  g.textBaseline = "middle";
  g.fillText(title, 52, 84);
  /* restrained abstract corner motif */
  g.globalAlpha = 0.5;
  g.strokeStyle = "#9db8d8";
  g.lineWidth = 3;
  g.beginPath();
  g.arc(452, 152, 52, Math.PI, Math.PI * 1.5);
  g.stroke();
  g.strokeStyle = "#c7a35f";
  g.beginPath();
  g.arc(452, 152, 34, Math.PI, Math.PI * 1.5);
  g.stroke();
  g.globalAlpha = 1;
  return c;
}

/* ---------- caches ---------- */
const TEX_CACHE = {};

function cached(key, make) {
  if (TEX_CACHE[key]) return TEX_CACHE[key];
  TEX_CACHE[key] = make();
  return TEX_CACHE[key];
}

export function getPaverTexture() {
  return cached("paver", makePaverTexture);
}

export function getFloorFamilyTexture(family) {
  if (family === "vinyl") return cached("floor:vinyl", makeVinylTexture);
  if (family === "carpet") return cached("floor:carpet", makeCarpetTexture);
  if (family === "polished")
    return cached("floor:polished", makePolishedTexture);
  if (family === "terrazzo")
    return cached("floor:terrazzo", makeTerrazzoTexture);
  if (family === "tech") return cached("floor:tech", makeTechTexture);
  if (family === "wood") return cached("floor:wood", makeWoodTexture);
  return cached("floor:vinyl", makeVinylTexture);
}

export function getWallTexture() {
  return cached("wall", makeWallTexture);
}

export function getCeilingTexture() {
  return cached("ceiling", makeCeilingTexture);
}

export function getFallbackTexture() {
  return cached("fallback", makeFallbackTexture);
}

export function getOutdoorGroundTexture() {
  return cached("outdoorGround", makeOutdoorGroundTexture);
}

export function getMuralTexture(seed) {
  return cached("mural:" + seed, function () {
    return makeMuralTexture(seed);
  });
}

export function getScreenTexture(key) {
  if (key === "screenOffice")
    return cached("screen:screenOffice", function () {
      const t0 = performance.now();
      const t = finishCanvasTexture(
        screenOfficeCanvas(),
        "screen:screenOffice",
        t0,
        { clamp: true },
      );
      return t;
    });
  if (key === "screenLab")
    return cached("screen:screenLab", function () {
      const t0 = performance.now();
      return finishCanvasTexture(screenLabCanvas(), "screen:screenLab", t0, {
        clamp: true,
      });
    });
  if (key === "boardDash")
    return cached("screen:boardDash", function () {
      const t0 = performance.now();
      return finishCanvasTexture(boardDashCanvas(), "screen:boardDash", t0, {
        clamp: true,
      });
    });
  if (key === "boardSlide")
    return cached("screen:boardSlide:" + SLIDE_TITLE, function () {
      const t0 = performance.now();
      return finishCanvasTexture(
        boardSlideCanvas(SLIDE_TITLE),
        "screen:boardSlide",
        t0,
        { clamp: true },
      );
    });
  return null;
}

/* Pre-generate every procedural colour texture once during initGL so no
   floor switch or mode switch ever triggers canvas generation. */
export function initAllSurfaceTextures() {
  const t0 = performance.now();
  getPaverTexture();
  Object.keys(FLOOR_FAMILIES).forEach(getFloorFamilyTexture);
  getWallTexture();
  getCeilingTexture();
  getFallbackTexture();
  getOutdoorGroundTexture();
  for (let s = 0; s < 5; s++) getMuralTexture(s);
  SCREEN_KEYS.forEach(getScreenTexture);
  return +(performance.now() - t0).toFixed(2);
}

/* ============================================================
   World-scale UV mapping helper (VIS-02C)
   ============================================================ */
/** Rewrite a BoxGeometry's UVs so one texture period = `period` metres on
 *  every face. Safe to call repeatedly (it resets base UVs, not multiplies).
 *  BoxGeometry face order: +x, -x, +y, -y, +z, -z (4 verts each). */
export function applyBoxWorldUV(geometry, w, h, d, period) {
  const uv = geometry && geometry.attributes && geometry.attributes.uv;
  if (!uv || uv.count < 24) return;
  const p = period || 1;
  const su = [d / p, d / p, w / p, w / p, w / p, w / p];
  const sv = [h / p, h / p, d / p, d / p, h / p, h / p];
  const baseU = [0, 1, 0, 1];
  const baseV = [1, 1, 0, 0];
  for (let f = 0; f < 6; f++) {
    for (let k = 0; k < 4; k++) {
      const i = f * 4 + k;
      uv.setXY(i, baseU[k] * su[f], baseV[k] * sv[f]);
    }
  }
  uv.needsUpdate = true;
}
