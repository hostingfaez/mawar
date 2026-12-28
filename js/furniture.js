/* ============================================================
   Blok Mawar — furniture & stair generator (three.js)
   ------------------------------------------------------------
   Every piece is built from primitives and merged into one mesh
   per material, so a whole floor stays at ~10 draw calls.
   All units are metres. Room rects arrive in world space as
   { x1, z1, x2, z2 } with y = 0 at finished floor level.
   ============================================================ */

import * as THREE from "three";
import { mergeGeometries } from "../vendor/BufferGeometryUtils.js";
import { getScreenTexture, setSlideTitle } from "./textures.js";

/* ---------- materials (module-level cache, never disposed) ---------- */

/* VIS-01: restrained per-material envMapIntensity (r160 property). The
   scene.environment still applies only when the PMREM path is active; on
   the no-environment fallback these values are inert. */
const MAT_DEFS = {
  desk: {
    color: 0xdfe7f2,
    roughness: 0.66,
    metalness: 0.06,
    envMapIntensity: 0.3,
  },
  deskTop: {
    color: 0xf1f5fa,
    roughness: 0.42,
    metalness: 0.1,
    envMapIntensity: 0.35,
  },
  chair: {
    color: 0x33445e,
    roughness: 0.84,
    metalness: 0.05,
    envMapIntensity: 0.3,
  },
  cushion: {
    color: 0x6a82a6,
    roughness: 0.96,
    metalness: 0.0,
    envMapIntensity: 0.3,
  },
  /* dark CCTV lens glass (kept as the original dark screen material) */
  screen: {
    color: 0x0b1524,
    roughness: 0.26,
    metalness: 0.25,
    emissive: 0x2b82d8,
    emissiveIntensity: 1.1,
    envMapIntensity: 0.4,
  },
  /* VIS-02D: procedural display content (emissiveMap attached in getMat;
     white emissive so the canvas content colour is preserved; restrained
     intensities tuned under the accepted VIS-01 lighting) */
  screenOffice: {
    color: 0x0a0f16,
    roughness: 0.2,
    metalness: 0.05,
    emissive: 0xffffff,
    emissiveIntensity: 1.15,
    envMapIntensity: 0.4,
  },
  screenLab: {
    color: 0x0a0f16,
    roughness: 0.2,
    metalness: 0.05,
    emissive: 0xffffff,
    emissiveIntensity: 1.15,
    envMapIntensity: 0.4,
  },
  boardDash: {
    color: 0x0a1424,
    roughness: 0.28,
    metalness: 0.12,
    emissive: 0xffffff,
    emissiveIntensity: 1.25,
    envMapIntensity: 0.4,
  },
  boardSlide: {
    color: 0x0a1424,
    roughness: 0.28,
    metalness: 0.12,
    emissive: 0xffffff,
    emissiveIntensity: 1.05,
    envMapIntensity: 0.4,
  },
  bezel: {
    color: 0x141a24,
    roughness: 0.52,
    metalness: 0.05,
    envMapIntensity: 0.9,
  },
  board: {
    color: 0x0a1424,
    roughness: 0.28,
    metalness: 0.2,
    emissive: 0x2e86d8,
    emissiveIntensity: 1.2,
    envMapIntensity: 0.4,
  },
  white: {
    color: 0xeef3fa,
    roughness: 0.52,
    metalness: 0.05,
    envMapIntensity: 0.3,
  },
  rack: {
    color: 0x161f2f,
    roughness: 0.42,
    metalness: 0.62,
    envMapIntensity: 1.0,
  },
  rackfac: {
    color: 0x0a0f18,
    roughness: 0.34,
    metalness: 0.55,
    envMapIntensity: 1.0,
  },
  led: {
    color: 0x0a1524,
    roughness: 0.32,
    metalness: 0.32,
    emissive: 0x35e0a0,
    emissiveIntensity: 1.9,
    envMapIntensity: 0.4,
  },
  wood: {
    color: 0xb07f4e,
    roughness: 0.62,
    metalness: 0.03,
    envMapIntensity: 0.3,
  },
  woodDark: {
    color: 0x8a5c34,
    roughness: 0.68,
    metalness: 0.03,
    envMapIntensity: 0.3,
  },
  sofa: {
    color: 0x3d6f9e,
    roughness: 0.9,
    metalness: 0.0,
    envMapIntensity: 0.3,
  },
  part: {
    color: 0xc9d3e2,
    roughness: 0.72,
    metalness: 0.04,
    envMapIntensity: 0.3,
  },
  plant: {
    color: 0x2f9e63,
    roughness: 0.88,
    metalness: 0.0,
    envMapIntensity: 0.3,
  },
  plant2: {
    color: 0x227a4a,
    roughness: 0.9,
    metalness: 0.0,
    envMapIntensity: 0.3,
  },
  pot: {
    color: 0x8d5a3b,
    roughness: 0.74,
    metalness: 0.03,
    envMapIntensity: 0.3,
  },
  soil: {
    color: 0x402619,
    roughness: 1.0,
    metalness: 0.0,
    envMapIntensity: 0.3,
  },
  stair: {
    color: 0xa8a296,
    roughness: 0.78,
    metalness: 0.08,
    envMapIntensity: 0.35,
  },
  metal: {
    color: 0x93a2b8,
    roughness: 0.32,
    metalness: 0.8,
    envMapIntensity: 1.1,
  },
  glass: {
    color: 0x9fd4ee,
    roughness: 0.06,
    metalness: 0.15,
    transparent: true,
    opacity: 0.26,
    envMapIntensity: 1.0,
  },
  sign: {
    color: 0x1f3d6b,
    roughness: 0.38,
    metalness: 0.24,
    envMapIntensity: 0.5,
  },
  signLit: {
    color: 0x2f7fe0,
    roughness: 0.3,
    metalness: 0.15,
    emissive: 0x2f7fe0,
    emissiveIntensity: 0.85,
    envMapIntensity: 0.4,
  },
  rug: {
    color: 0x8a3f4c,
    roughness: 0.98,
    metalness: 0.0,
    envMapIntensity: 0.3,
  },
};

const MAT_CACHE = {};
const SCREEN_MAP_KEYS = {
  screenOffice: "screenOffice",
  screenLab: "screenLab",
  boardDash: "boardDash",
  boardSlide: "boardSlide",
};

function getMat(key) {
  if (MAT_CACHE[key]) return MAT_CACHE[key];
  const def = Object.assign({}, MAT_DEFS[key] || MAT_DEFS.metal);
  if (SCREEN_MAP_KEYS[key])
    def.emissiveMap = getScreenTexture(SCREEN_MAP_KEYS[key]);
  const m = new THREE.MeshStandardMaterial(def);
  m.userData.surfaceKey = key;
  MAT_CACHE[key] = m;
  return m;
}

/* VIS-02D/warm-up: ensure all screen-content material variants exist so
   the APP can compile them at initialization (flat program count). */
export function warmUpSurfaceMaterials() {
  return ["screenOffice", "screenLab", "boardDash", "boardSlide"].map(getMat);
}

/* ---------- builder ---------- */

export function createBuilder(opts) {
  opts = opts || {};
  const bins = new Map();
  const colliders = [];
  const collide = opts.collide !== false; // stairs are walked *on*, not into

  function bin(k) {
    if (!bins.has(k)) bins.set(k, []);
    return bins.get(k);
  }

  const B = {
    box(k, w, h, d, x, y, z, ry, solid) {
      if (w <= 0 || h <= 0 || d <= 0) return;
      const g = new THREE.BoxGeometry(w, h, d);
      if (ry) g.rotateY(ry);
      g.translate(x, y, z);
      bin(k).push(g);

      /* walkable solid: record an AABB for anything a person cannot
         step over (tall enough) and cannot squeeze through (wide) */
      if (solid !== false && collide && h >= 0.5 && (w >= 0.35 || d >= 0.35)) {
        let aw = w,
          ad = d;
        if (ry) {
          const c = Math.abs(Math.cos(ry)),
            s = Math.abs(Math.sin(ry));
          const nw = w * c + d * s,
            nd = w * s + d * c;
          aw = nw;
          ad = nd;
        }
        colliders.push({
          x1: x - aw / 2,
          z1: z - ad / 2,
          x2: x + aw / 2,
          z2: z + ad / 2,
        });
      }
    },

    cyl(k, rt, rb, h, x, y, z, seg) {
      if (h <= 0) return;
      const g = new THREE.CylinderGeometry(rt, rb, h, seg || 14);
      g.translate(x, y, z);
      bin(k).push(g);
      if (collide && h >= 0.5 && Math.max(rt, rb) >= 0.3) {
        const r = Math.max(rt, rb);
        colliders.push({ x1: x - r, z1: z - r, x2: x + r, z2: z + r });
      }
    },

    sph(k, r, x, y, z) {
      const g = new THREE.SphereGeometry(r, 12, 9);
      g.translate(x, y, z);
      bin(k).push(g);
    },

    /** Register an explicit collision footprint without adding visual
     *  geometry (used when a realistic multi-part table/leg assembly must
     *  preserve the original solid table footprint for the walker). */
    block(x, z, w, d) {
      if (!collide || !(w > 0) || !(d > 0)) return;
      colliders.push({
        x1: x - w / 2,
        z1: z - d / 2,
        x2: x + w / 2,
        z2: z + d / 2,
      });
    },

    /** AABBs collected for the walkthrough collision system */
    colliders() {
      return colliders;
    },

    build() {
      const group = new THREE.Group();
      for (const [k, list] of bins) {
        if (!list.length) continue;
        let geo = null;
        if (list.length === 1) {
          geo = list[0];
        } else {
          geo = mergeGeometries(list, false);
          if (!geo) {
            console.warn("[furniture] merge failed:", k);
            continue;
          }
          list.forEach((g) => g.dispose());
        }
        const mesh = new THREE.Mesh(geo, getMat(k));
        mesh.userData.keepMat = true; // shared material — never dispose
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        group.add(mesh);
      }
      bins.clear();
      return group;
    },
  };

  return B;
}

/* ---------- placement helper: local offset -> world, rotated ---------- */

function place(B, cx, cz, a) {
  const c = Math.cos(a),
    s = Math.sin(a);
  return function (k, w, h, d, lx, ly, lz) {
    const x = cx + lx * c - lz * s;
    const z = cz + lx * s + lz * c;
    B.box(k, w, h, d, x, ly, z, a);
  };
}

/* ---------- primitives ---------- */

/* Exported for the chair/round-table geometry regression tests. */
export function workstation(B, cx, cz, a, screenKey) {
  const p = place(B, cx, cz, a);
  const sk = screenKey || "screenLab";
  /* desk — top, modesty panel, end panels, drawer pedestal */
  p("deskTop", 1.46, 0.05, 0.76, 0, 0.735, 0);
  p("desk", 1.36, 0.42, 0.05, 0, 0.5, -0.33); // modesty panel
  p("desk", 0.05, 0.71, 0.72, -0.7, 0.355, 0); // end panel
  p("desk", 0.05, 0.71, 0.72, 0.7, 0.355, 0);
  p("metal", 0.06, 0.06, 0.62, -0.66, 0.03, 0); // feet
  p("metal", 0.06, 0.06, 0.62, 0.66, 0.03, 0);
  p("desk", 0.42, 0.6, 0.58, 0.44, 0.31, 0.02); // pedestal
  p("metal", 0.3, 0.02, 0.02, 0.44, 0.42, -0.29); // drawer pulls
  p("metal", 0.3, 0.02, 0.02, 0.44, 0.24, -0.29);
  p("metal", 0.3, 0.02, 0.02, 0.44, 0.12, -0.29);

  /* monitor — bezel, panel, stand, base */
  p("bezel", 0.62, 0.39, 0.045, 0, 1.075, -0.22);
  p(sk, 0.55, 0.32, 0.04, 0, 1.075, -0.212); // display faces the chair (+z): 5.5 mm proud of the bezel, never coplanar with it
  p("metal", 0.11, 0.24, 0.05, 0, 0.855, -0.22);
  p("metal", 0.34, 0.025, 0.2, 0, 0.755, -0.17);

  /* input devices */
  p("bezel", 0.4, 0.022, 0.15, -0.1, 0.772, -0.02);
  p("bezel", 0.1, 0.022, 0.14, 0.24, 0.772, -0.02);
  p("white", 0.26, 0.016, 0.06, -0.1, 0.786, -0.02); // keys
  /* small stack of paper + mug for life */
  p("white", 0.2, 0.03, 0.28, -0.52, 0.775, 0.14);
  p("white", 0.11, 0.12, 0.11, 0.3, 0.815, 0.22);

  /* chair sits behind the desk, in the same rotated frame */
  const cc = Math.cos(a),
    ss = Math.sin(a);
  taskChair(B, cx - 0.72 * ss, cz + 0.72 * cc, a);
}

export function taskChair(B, cx, cz, a) {
  /* Chair-local placement: component CENTRES follow place()'s XZ rotation
     (the furniture-wide convention: forward/facing = (sin a, -cos a), so
     a=0 faces -z, a=PI/2 faces +x). Box GEOMETRY must be rotated by -a:
     THREE.BufferGeometry.rotateY(+a) maps local X/Z with the opposite sign
     to place()'s position mapping. At cardinal angles (0/±90/180°) the box
     shapes are unchanged (180° symmetry); at arbitrary round-table angles
     (±30°, ±150°, 72° steps) every component now stays aligned with its
     centre instead of being mirrored. Chair centres, dimensions and
     materials are unchanged. */
  const c = Math.cos(a),
    s = Math.sin(a);
  const p = function (k, w, h, d, lx, ly, lz) {
    const x = cx + lx * c - lz * s;
    const z = cz + lx * s + lz * c;
    B.box(k, w, h, d, x, ly, z, -a);
  };
  /* seat with a cushion, back, armrests, gas lift and 5-star base */
  p("chair", 0.48, 0.09, 0.47, 0, 0.465, 0);
  p("cushion", 0.44, 0.06, 0.43, 0, 0.535, 0);
  p("chair", 0.46, 0.56, 0.08, 0, 0.8, 0.215);
  p("cushion", 0.42, 0.48, 0.05, 0, 0.8, 0.165);
  p("metal", 0.035, 0.055, 0.32, -0.252, 0.685, 0.03); // slim arm pads
  p("metal", 0.035, 0.055, 0.32, 0.252, 0.685, 0.03);
  p("metal", 0.035, 0.14, 0.035, -0.252, 0.6, -0.11); // arm posts
  p("metal", 0.035, 0.14, 0.035, 0.252, 0.6, -0.11);
  p("metal", 0.035, 0.14, 0.035, -0.252, 0.6, 0.17);
  p("metal", 0.035, 0.14, 0.035, 0.252, 0.6, 0.17);
  p("metal", 0.09, 0.36, 0.09, 0, 0.27, 0.02); // gas lift
  p("metal", 0.3, 0.05, 0.09, 0, 0.06, 0.02); // star base
  p("metal", 0.09, 0.05, 0.3, 0, 0.06, 0.02);
  p("rubber", 0.09, 0.08, 0.09, 0, 0.04, 0.19); // casters
  p("rubber", 0.09, 0.08, 0.09, 0, 0.04, -0.15);
  p("rubber", 0.09, 0.08, 0.09, 0.17, 0.04, 0.02);
  p("rubber", 0.09, 0.08, 0.09, -0.17, 0.04, 0.02);
}

function sofa(B, cx, cz, a, len) {
  const p = place(B, cx, cz, a);
  const L = len || 1.9;
  p("sofa", L, 0.3, 0.88, 0, 0.22, 0); // frame
  p("cushion", L - 0.26, 0.16, 0.7, 0, 0.44, 0.04); // seat cushion
  p("cushion", L - 0.3, 0.1, 0.62, 0, 0.56, 0.02); // back cushion
  p("sofa", L, 0.52, 0.22, 0, 0.52, -0.32); // back
  p("sofa", 0.2, 0.44, 0.88, -L / 2 + 0.1, 0.42, 0);
  p("sofa", 0.2, 0.44, 0.88, L / 2 - 0.1, 0.42, 0);
  p("woodDark", 0.12, 0.16, 0.12, -L / 2 + 0.22, 0.08, -0.3); // feet
  p("woodDark", 0.12, 0.16, 0.12, L / 2 - 0.22, 0.08, -0.3);
  p("woodDark", 0.12, 0.16, 0.12, -L / 2 + 0.22, 0.08, 0.3);
  p("woodDark", 0.12, 0.16, 0.12, L / 2 - 0.22, 0.08, 0.3);
}

function plant(B, cx, cz) {
  B.cyl("pot", 0.26, 0.2, 0.4, cx, 0.2, cz, 16);
  B.cyl("pot", 0.29, 0.29, 0.07, cx, 0.42, cz, 16); // rim
  B.cyl("soil", 0.245, 0.245, 0.05, cx, 0.435, cz, 16);
  B.cyl("woodDark", 0.05, 0.07, 0.34, cx, 0.61, cz, 10); // trunk
  B.sph("plant", 0.46, cx, 1.02, cz);
  B.sph("plant2", 0.32, cx + 0.26, 1.3, cz - 0.16);
  B.sph("plant", 0.28, cx - 0.24, 1.24, cz + 0.2);
  B.sph("plant2", 0.24, cx + 0.06, 1.5, cz + 0.1);
  B.sph("plant", 0.2, cx - 0.14, 1.52, cz - 0.14);
}

function serverRack(B, cx, cz, a) {
  const p = place(B, cx, cz, a);
  p("rack", 0.92, 2.05, 1.25, 0, 1.025, 0);
  p("rackfac", 0.82, 1.92, 0.07, 0, 1.025, -0.635); // bezel
  p("rackfac", 0.72, 1.78, 0.03, 0, 1.025, -0.678); // inner face
  /* rails + server blades */
  p("metal", 0.05, 1.78, 0.03, -0.355, 1.025, -0.7);
  p("metal", 0.05, 1.78, 0.03, 0.355, 1.025, -0.7);
  for (let i = 0; i < 8; i++) {
    p("rackfac", 0.68, 0.11, 0.02, 0, 0.3 + i * 0.2, -0.702);
    p("led", 0.05, 0.03, 0.02, -0.29, 0.3 + i * 0.2, -0.716);
  }
  p("led", 0.52, 0.05, 0.03, 0, 1.92, -0.716);
  p("led", 0.28, 0.05, 0.03, -0.18, 1.8, -0.716);
  p("rubber", 0.1, 0.08, 0.1, -0.36, 0.04, -0.5); // casters
  p("rubber", 0.1, 0.08, 0.1, 0.36, 0.04, -0.5);
}

function netRack(B, cx, cz, a) {
  const p = place(B, cx, cz, a);
  p("rack", 0.7, 2.0, 0.85, 0, 1.0, 0);
  p("rackfac", 0.62, 1.88, 0.06, 0, 1.01, -0.435);
  p("metal", 0.04, 1.72, 0.03, -0.275, 1.01, -0.462);
  p("metal", 0.04, 1.72, 0.03, 0.275, 1.01, -0.462);
  for (let i = 0; i < 7; i++) {
    p("rackfac", 0.56, 0.1, 0.02, 0, 0.32 + i * 0.21, -0.468);
    p("led", 0.045, 0.028, 0.02, -0.23, 0.32 + i * 0.21, -0.482);
  }
  p("led", 0.42, 0.05, 0.03, 0, 1.86, -0.482);
  p("rubber", 0.09, 0.08, 0.09, -0.28, 0.04, -0.34);
  p("rubber", 0.09, 0.08, 0.09, 0.28, 0.04, -0.34);
}

/* ---------- building infrastructure: Wi-Fi AP + CCTV ---------- */

/** Wall-mounted Wi-Fi access point: flat body, status LEDs, two antennas.
 *  Mounted at (x, y, z); `a` rotates it so the face looks into the room
 *  (0 = face +z, PI = face -z, PI/2 = face +x, -PI/2 = face -x). */
export function accessPoint(B, x, y, z, a) {
  const p = place(B, x, z, a);
  p("white", 0.46, 0.3, 0.12, 0, y, 0); // body
  p("part", 0.4, 0.24, 0.02, 0, y, 0.072); // face plate
  p("led", 0.055, 0.035, 0.02, -0.12, y - 0.03, 0.086); // status LEDs
  p("led", 0.055, 0.035, 0.02, 0.12, y - 0.03, 0.086);
  p("metal", 0.03, 0.32, 0.03, -0.15, y + 0.3, -0.02); // antennas
  p("metal", 0.03, 0.32, 0.03, 0.15, y + 0.3, -0.02);
}

/** IP CCTV bullet camera on a wall bracket, aimed into the room.
 *  The mounting face sits at local z≈0 against the wall; the body and
 *  lens reach out along +z into the room. */
export function cctvCam(B, x, y, z, a) {
  const p = place(B, x, z, a);
  p("metal", 0.13, 0.26, 0.05, 0, y + 0.18, 0.02); // wall plate
  p("metal", 0.07, 0.07, 0.16, 0, y + 0.18, 0.13); // arm
  p("rackfac", 0.16, 0.16, 0.4, 0, y + 0.13, 0.36); // bullet body
  p("metal", 0.15, 0.15, 0.06, 0, y + 0.13, 0.585); // lens hood
  p("led", 0.12, 0.12, 0.02, 0, y + 0.13, 0.62); // IR ring
  p("screen", 0.09, 0.09, 0.03, 0, y + 0.13, 0.628); // lens
}

/* Exported for the chair/round-table geometry regression tests. */
export function roundTable(B, cx, cz, r, chairs, faceOut) {
  B.cyl("wood", r, r, 0.06, cx, 0.745, cz, 24);
  B.cyl("woodDark", r - 0.04, r - 0.04, 0.07, cx, 0.695, cz, 24); // apron
  B.cyl("metal", 0.1, 0.16, 0.62, cx, 0.385, cz, 14);
  B.cyl("metal", 0.36, 0.36, 0.05, cx, 0.045, cz, 18);
  const n = chairs || 4;
  for (let i = 0; i < n; i++) {
    const ang = (i / n) * Math.PI * 2;
    const d = r + 0.58;
    const x = cx + Math.cos(ang) * d;
    const z = cz + Math.sin(ang) * d;
    /* place()'s sitter-facing direction for chair angle a is
       (sin a, -cos a). A chair at angle `ang` around the table faces the
       table centre when a = ang - PI/2, and away when a = ang + PI/2.
       (The previous PI/2 - ang / -PI/2 - ang formulas mirrored this
       convention and left the false/face-out chairs facing incorrectly.) */
    taskChair(B, x, z, faceOut ? ang + Math.PI / 2 : ang - Math.PI / 2);
  }
}

function whiteboard(B, rect, side, width, keep) {
  const cx = (rect.x1 + rect.x2) / 2;
  const cz = (rect.z1 + rect.z2) / 2;
  const w = Math.min(width || 3.4, (rect.x2 - rect.x1) * 0.6);
  /* never board over a doorway */
  const half = w / 2 + 0.15;
  const probe =
    side === "n"
      ? { x: cx, z: rect.z1 + 0.2 }
      : side === "s"
        ? { x: cx, z: rect.z2 - 0.2 }
        : side === "w"
          ? { x: rect.x1 + 0.2, z: cz }
          : { x: rect.x2 - 0.2, z: cz };
  if (
    !free(
      probe.x,
      probe.z,
      side === "n" || side === "s" ? half : 0.15,
      side === "n" || side === "s" ? 0.15 : half,
      keep,
    )
  )
    return;

  /* frame, board, pen tray */
  const fx = side === "n" || side === "s" ? w + 0.09 : 0.09;
  const fz = side === "n" || side === "s" ? 0.09 : w + 0.09;
  const bx = side === "n" || side === "s" ? w : 0.06;
  const bz = side === "n" || side === "s" ? 0.06 : w;
  const off = 0.12;
  const ox = side === "w" ? rect.x1 + off : side === "e" ? rect.x2 - off : cx;
  const oz = side === "n" ? rect.z1 + off : side === "s" ? rect.z2 - off : cz;
  B.box("metal", fx, 1.22, fz, ox, 1.56, oz, 0);
  B.box("white", bx, 1.1, bz, ox, 1.56, oz, 0);
  B.box(
    "metal",
    side === "n" || side === "s" ? w * 0.5 : 0.1,
    0.05,
    side === "n" || side === "s" ? 0.1 : w * 0.5,
    ox,
    0.98,
    side === "n" ? oz + 0.1 : side === "s" ? oz - 0.1 : oz,
    0,
  );
}

/* ---------- layout algorithms ---------- */

function inset(rect, m) {
  return { x1: rect.x1 + m, z1: rect.z1 + m, x2: rect.x2 - m, z2: rect.z2 - m };
}

/** Fill a rect with `n` workstations laid out on a grid. */
function fillWorkstations(B, rect, n, opt) {
  opt = opt || {};
  const keep = opt.keep;
  const r = inset(rect, opt.pad != null ? opt.pad : 1.3);
  const W = r.x2 - r.x1,
    D = r.z2 - r.z1;
  if (W < 2.4 || D < 2.4 || n <= 0) return;

  const cellW = 1.85,
    cellD = 2.15;
  let cols = Math.max(1, Math.min(n, Math.floor(W / cellW)));
  let rows = Math.ceil(n / cols);
  if (rows * cellD > D) {
    const maxRows = Math.max(1, Math.floor(D / cellD));
    cols = Math.min(n, Math.ceil(n / maxRows));
    rows = Math.ceil(n / cols);
  }
  const pitchX = W / cols;
  const pitchZ = Math.min(cellD * 1.3, D / rows);
  const zStart = r.z1 + (D - pitchZ * rows) / 2;
  const face = opt.face || 0;
  const screenKey = opt.screenKey || "screenLab";

  let i = 0;
  for (let row = 0; row < rows && i < n; row++) {
    const cz = zStart + pitchZ * (row + 0.5);
    for (let c = 0; c < cols && i < n; c++) {
      const cx = r.x1 + pitchX * (c + 0.5);
      if (free(cx, cz, 0.8, 0.9, keep)) {
        workstation(B, cx, cz, face, screenKey);
        i++;
      }
    }
  }
}

/** Open-plan / cellular offices: desks plus partition panels. */
function fillOffices(B, rect, n, opt) {
  opt = opt || {};
  const keep = opt.keep;
  const r = inset(rect, 1.1);
  const W = r.x2 - r.x1,
    D = r.z2 - r.z1;
  if (W < 3 || D < 3 || n <= 0) return;

  const corridor = Math.min(3.2, D * 0.26);
  const bandD = D - corridor;
  let perRow = Math.max(1, Math.floor(W / 3.4));
  let rows = Math.ceil(n / perRow);
  while (rows * 3.7 > bandD && perRow < n) {
    perRow++;
    rows = Math.ceil(n / perRow);
  }
  perRow = Math.min(perRow, n);
  rows = Math.ceil(n / perRow);

  const pitchX = W / perRow;
  const pitchZ = bandD / rows;
  const zTop = r.z1;

  let i = 0;
  for (let row = 0; row < rows && i < n; row++) {
    const cz = zTop + pitchZ * (row + 0.5);
    // north row backs onto the exterior wall, so it faces into the room
    const face = row % 2 === 0 ? Math.PI : 0;
    for (let c = 0; c < perRow && i < n; c++) {
      const cx = r.x1 + pitchX * (c + 0.5);
      if (!free(cx, cz, 0.8, 0.9, keep)) continue;
      workstation(B, cx, cz, face, opt.screenKey || "screenOffice");
      i++;
      if (c > 0) {
        const pd = Math.min(pitchZ - 0.4, 2.4);
        /* never let a desk partition land in a keep-out zone */
        if (free(r.x1 + pitchX * c, cz, 0.05, pd / 2, keep)) {
          B.box("part", 0.09, 1.45, pd, r.x1 + pitchX * c, 0.725, cz);
        }
      }
    }
    if (row > 0) {
      /* the row partition must never cross a keep-out zone (stair cores,
         doorway approaches) — draw it in segments between them */
      partitionRun(B, r.x1, r.x2, zTop + pitchZ * row, keep);
    }
  }
}

/** A partition run along x at z, drawn in segments so it never crosses a
 *  keep-out box the line passes through (stair core, doorway approach).
 *  Same cut-and-fill idea as the doorway cutting in app.js walls. */
function partitionRun(B, x1, x2, z, keep) {
  const cuts = [];
  (keep || []).forEach(function (k) {
    if (z >= k.z1 - 0.05 && z <= k.z2 + 0.05 && k.x2 > x1 && k.x1 < x2) {
      cuts.push([Math.max(k.x1, x1), Math.min(k.x2, x2)]);
    }
  });
  cuts.sort(function (a, b) {
    return a[0] - b[0];
  });
  let cur = x1;
  cuts.forEach(function (c) {
    if (c[0] - cur > 0.3) {
      B.box("part", c[0] - cur, 1.45, 0.09, (cur + c[0]) / 2, 0.725, z);
    }
    cur = Math.max(cur, c[1]);
  });
  if (x2 - cur > 0.3) {
    B.box("part", x2 - cur, 1.45, 0.09, (cur + x2) / 2, 0.725, z);
  }
}

/** Seminar / lecture room: screen on the north wall, chairs in rows. */
function fillSeminar(B, rect, n, keep, roomName) {
  const r = inset(rect, 1.4);
  const W = r.x2 - r.x1,
    D = r.z2 - r.z1;
  if (W < 4 || D < 4 || n <= 0) return;

  // presentation screen (title slide uses the approved room name)
  if (roomName) setSlideTitle(roomName);
  const sw = Math.min(5.2, W * 0.55);
  B.box("boardSlide", sw, 2.0, 0.12, (r.x1 + r.x2) / 2, 1.75, r.z1 + 0.14, 0);
  B.box(
    "desk",
    Math.min(2.2, W * 0.3),
    0.76,
    0.62,
    (r.x1 + r.x2) / 2,
    0.38,
    r.z1 + 1.5,
    0,
  );

  const seatD = D - 2.6;
  let cols = Math.max(1, Math.min(n, Math.floor(W / 1.05)));
  let rows = Math.ceil(n / cols);
  while (rows * 1.15 > seatD && cols < n) {
    cols++;
    rows = Math.ceil(n / cols);
  }
  cols = Math.min(cols, n);
  rows = Math.ceil(n / cols);

  const pitchX = W / cols;
  const pitchZ = Math.min(1.35, seatD / rows);
  const zStart = r.z1 + 2.6 + (seatD - pitchZ * rows) / 2;

  for (let row = 0; row < rows; row++) {
    const cz = zStart + pitchZ * (row + 0.5);
    for (let c = 0; c < cols; c++) {
      const cx = r.x1 + pitchX * (c + 0.5);
      /* presentation screen is on the north wall (-z); chairs face north
         toward it (facing convention: a=0 -> (0,-1)). The previous PI
         angle faced every seminar chair south, away from the screen. */
      if (free(cx, cz, 0.3, 0.3, keep)) taskChair(B, cx, cz, 0);
    }
  }
}

/** Boardroom: oval-ish table with chairs all round. */
function fillConference(B, rect, n, keep) {
  const r = inset(rect, 1.6);
  const W = r.x2 - r.x1,
    D = r.z2 - r.z1;
  if (W < 4 || D < 4) return;
  const cx = (r.x1 + r.x2) / 2,
    cz = (r.z1 + r.z2) / 2;

  const tw = Math.min(W * 0.62, 5.6);
  const td = Math.min(D * 0.34, 2.0);
  if (!free(cx, cz, tw / 2, td / 2, keep)) return;
  /* Realistic boardroom table: thin tabletop + under-top apron + trestle
     legs and feet, leaving legroom instead of a solid block. The original
     table footprint (tw x td) stays blocked for the walker via block(). */
  B.box("wood", tw, 0.07, td, cx, 0.725, cz, 0, false); // top 0.69..0.76
  B.box("wood", tw - 0.4, 0.09, 0.12, cx, 0.655, cz, 0, false); // apron
  const supportXs = [cx - tw / 2 + 0.95, cx + tw / 2 - 0.95];
  supportXs.forEach(function (sx) {
    [-1, 1].forEach(function (sz) {
      B.box(
        "wood",
        0.14,
        0.7,
        0.14,
        sx,
        0.35,
        cz + sz * (td / 2 - 0.28),
        0,
        false,
      );
    });
    B.box("metal", 0.1, 0.06, td - 0.5, sx, 0.03, cz, 0, false); // foot rail
  });
  B.block(cx, cz, tw, td);

  const count = n || 12;
  const perSide = Math.max(2, Math.floor(count / 2) - 1);
  const along = tw - 1.1;
  for (let i = 0; i < perSide; i++) {
    const t = perSide === 1 ? 0.5 : i / (perSide - 1);
    const x = cx - along / 2 + along * t;
    /* north-side chairs face south (+z) into the table: a=PI; south-side
       chairs face north (-z): a=0 (previous angles faced outward). */
    if (free(x, cz - td / 2 - 0.62, 0.3, 0.3, keep))
      taskChair(B, x, cz - td / 2 - 0.62, Math.PI);
    if (free(x, cz + td / 2 + 0.62, 0.3, 0.3, keep))
      taskChair(B, x, cz + td / 2 + 0.62, 0);
  }
  if (free(cx - tw / 2 - 0.62, cz, 0.3, 0.3, keep))
    taskChair(B, cx - tw / 2 - 0.62, cz, Math.PI / 2);
  if (free(cx + tw / 2 + 0.62, cz, 0.3, 0.3, keep))
    taskChair(B, cx + tw / 2 + 0.62, cz, -Math.PI / 2);
}

/** Row of racks along the room, wrapped to fit. */
function fillRacks(B, rect, n, kind, keep) {
  const r = inset(rect, 1.0);
  const W = r.x2 - r.x1,
    D = r.z2 - r.z1;
  if (W < 2 || D < 2 || n <= 0) return;
  const along = W >= D ? "x" : "z";
  const body = kind === "net" ? 0.78 : 1.0;
  const gap = 1.25;
  const span = along === "x" ? W : D;
  let perRun = Math.max(1, Math.floor((span + gap) / (body + gap)));
  perRun = Math.min(perRun, n);
  const runs = Math.ceil(n / perRun);
  const pitch = span / perRun;

  for (let run = 0; run < runs; run++) {
    const off =
      along === "x"
        ? r.z1 + (D / runs) * (run + 0.5)
        : r.x1 + (W / runs) * (run + 0.5);
    for (let k = 0; k < perRun; k++) {
      const t = pitch * (k + 0.5);
      if (along === "x") {
        const cx = r.x1 + t;
        if (!free(cx, off, 0.6, 0.7, keep)) continue;
        if (kind === "net") netRack(B, cx, off, 0);
        else serverRack(B, cx, off, 0);
      } else {
        const cz = r.z1 + t;
        if (!free(off, cz, 0.6, 0.7, keep)) continue;
        if (kind === "net") netRack(B, off, cz, Math.PI / 2);
        else serverRack(B, off, cz, Math.PI / 2);
      }
    }
  }
}

/* ---------- keep-out zones (stair cores) ---------- */

function blocked(x, z, keep) {
  if (!keep) return false;
  for (let i = 0; i < keep.length; i++) {
    const k = keep[i];
    if (
      x >= k.x1 - 0.5 &&
      x <= k.x2 + 0.5 &&
      z >= k.z1 - 0.5 &&
      z <= k.z2 + 0.5
    )
      return true;
  }
  return false;
}

/** true when a footprint centred at (x,z) with half-size (hw,hd) is clear */
function free(x, z, hw, hd, keep) {
  if (!keep || !keep.length) return true;
  return (
    !blocked(x, z, keep) &&
    !blocked(x - hw, z - hd, keep) &&
    !blocked(x + hw, z - hd, keep) &&
    !blocked(x - hw, z + hd, keep) &&
    !blocked(x + hw, z + hd, keep)
  );
}

/** Backstage / preparation space: storage cabinets + long staging tables. */
function fillStorage(B, rect, keep) {
  const r = inset(rect, 1.0);
  const W = r.x2 - r.x1,
    D = r.z2 - r.z1;
  if (W < 2 || D < 2) return;

  /* Storage cabinets flush along the east wall (inner wall face is
     rect.x2 - 0.14). Correct orientation: depth (0.52) along x into the
     room, width (1.06) along z; a slightly wider wood top cap overlaps the
     body top so no faces are exactly coplanar (fixes the z-fighting strip
     from the old same-width wood band intersecting the body). */
  const cabN = Math.max(1, Math.min(4, Math.floor(D / 1.6)));
  const cabX = rect.x2 - 0.14 - 0.3;
  for (let i = 0; i < cabN; i++) {
    const cz = r.z1 + (D / cabN) * (i + 0.5);
    if (!free(cabX, cz, 0.4, 0.62, keep)) continue;
    B.box("part", 0.52, 1.86, 1.06, cabX, 0.93, cz, 0);
    B.box("wood", 0.56, 0.08, 1.12, cabX, 1.88, cz, 0, false);
  }

  /* Realistic staging tables: thin wood top, metal legs and end rails
     with clear legroom instead of a solid block; the original 2.4 x 0.8
     table footprint stays blocked for the walker via block(). */
  const tables = Math.max(1, Math.min(3, Math.floor(W / 3.4)));
  for (let i = 0; i < tables; i++) {
    const cx = r.x1 + (W / tables) * (i + 0.5);
    const cz = (r.z1 + r.z2) / 2;
    if (!free(cx, cz, 1.4, 0.7, keep)) continue;
    B.box("wood", 2.4, 0.06, 0.8, cx, 0.73, cz, 0, false); // top 0.70..0.76
    [-1, 1].forEach(function (sx) {
      [-1, 1].forEach(function (sz) {
        B.box(
          "metal",
          0.06,
          0.72,
          0.06,
          cx + sx * 1.05,
          0.36,
          cz + sz * 0.32,
          0,
          false,
        );
      });
      B.box("metal", 2.1, 0.04, 0.04, cx, 0.62, cz + sx * 0.32, 0, false);
    });
    B.block(cx, cz, 2.4, 0.8);
    /* chairs behind each table face north toward the table (a=0);
       the old PI angle faced them away from the staging table. */
    if (free(cx, cz + 1.1, 0.3, 0.3, keep)) taskChair(B, cx, cz + 1.1, 0);
    if (free(cx - 0.7, cz + 1.1, 0.3, 0.3, keep))
      taskChair(B, cx - 0.7, cz + 1.1, 0);
    if (free(cx + 0.7, cz + 1.1, 0.3, 0.3, keep))
      taskChair(B, cx + 0.7, cz + 1.1, 0);
  }

  /* spare chairs aligned along the west wall (inner wall face is
     rect.x1 + 0.14), facing east into the room (a=PI/2). */
  const chairs = Math.max(1, Math.min(3, Math.floor(D / 1.4)));
  const spareX = rect.x1 + 0.14 + 0.4;
  for (let i = 0; i < chairs; i++) {
    const cz = r.z1 + (D / chairs) * (i + 0.5);
    if (!free(spareX, cz, 0.3, 0.3, keep)) continue;
    taskChair(B, spareX, cz, Math.PI / 2);
  }
}

/* ---------- room furnishing dispatch ---------- */

export function furnishRoom(B, room, rect, keep) {
  const f = room.furn;
  if (!f || !rect) return;

  switch (f.kind) {
    case "lab":
      whiteboard(B, rect, "n", 4.2, keep);
      fillWorkstations(B, rect, f.count || room.pcs || 20, {
        face: 0,
        pad: 1.5,
        keep: keep,
        screenKey: "screenLab",
      });
      break;

    case "office":
      fillOffices(B, rect, f.count || 25, {
        keep: keep,
        screenKey: "screenOffice",
      });
      break;

    case "seminar":
      fillSeminar(B, rect, f.count || 40, keep, room.name);
      break;

    case "conference":
      fillConference(B, rect, f.count || 12, keep);
      break;

    case "racks":
      fillRacks(B, rect, f.count || 3, f.net ? "net" : "server", keep);
      break;

    case "stair":
      /* room already has its own walls + doorway, just the flight */
      buildStair(B, rect);
      break;

    case "storage":
      fillStorage(B, rect, keep);
      break;

    case "noc": {
      // operator desks facing the north video wall
      const split = rect.z1 + (rect.z2 - rect.z1) * 0.46;
      const deskZone = { x1: rect.x1, z1: split, x2: rect.x2, z2: rect.z2 };
      fillWorkstations(B, deskZone, f.count || 6, {
        face: 0,
        pad: 1.6,
        keep: keep,
        screenKey: "screenLab",
      });
      // Four server racks along the west wall, north of the west doorway,
      // fronts facing east into the room: clear of the central operator
      // sightline to the north-wall Grafana video wall, with side gaps for
      // access and full door clearance preserved.
      const rackCount = f.racks || 4;
      const rackX = rect.x1 + 0.14 + 0.34 + 0.625; // rear wall clearance
      const rackStartZ = rect.z1 + 1.8;
      for (let ri = 0; ri < rackCount; ri++) {
        serverRack(B, rackX, rackStartZ + ri * 2.0, Math.PI / 2);
      }
      // video wall: 1.8 m tall centred at 1.65 m -> spans 0.75..2.55 m,
      // clearing the 2.7 m ceiling (previous 2.4 m tall at y=1.85 reached
      // 3.05 m, clipping through the ceiling slab).
      const bw = Math.min(7.5, (rect.x2 - rect.x1) * 0.62);
      B.box(
        "boardDash",
        bw,
        1.8,
        0.16,
        (rect.x1 + rect.x2) / 2,
        1.65,
        rect.z1 + 0.18,
        0,
      );
      B.box(
        "rack",
        bw + 0.4,
        0.35,
        0.3,
        (rect.x1 + rect.x2) / 2,
        0.3,
        rect.z1 + 0.24,
        0,
      );
      break;
    }

    case "reception": {
      /* straight reception counter, faced with a wood front and a
         raised transaction top — no L-bend */
      const cx = rect.x1 + (rect.x2 - rect.x1) * 0.46;
      const cz = rect.z1 + (rect.z2 - rect.z1) * 0.3;
      if (free(cx, cz, 2.4, 1.1, keep)) {
        B.box("woodDark", 3.6, 1.06, 0.78, cx, 0.53, cz, 0);
        B.box("deskTop", 3.78, 0.07, 0.94, cx, 1.095, cz, 0); // top
        B.box("deskTop", 3.78, 0.06, 0.26, cx, 1.3, cz - 0.31, 0); // raised lip
        B.box("metal", 0.07, 0.06, 0.6, cx - 1.55, 1.145, cz, 0); // feet
        B.box("metal", 0.07, 0.06, 0.6, cx + 1.55, 1.145, cz, 0);
        /* receptionist side */
        B.box("screenOffice", 1.02, 0.58, 0.06, cx + 0.55, 1.46, cz + 0.2, 0);
        B.box("bezel", 1.12, 0.66, 0.05, cx + 0.55, 1.46, cz + 0.245, 0);
        B.box("metal", 0.1, 0.22, 0.05, cx + 0.55, 1.2, cz + 0.24, 0);
        B.box("bezel", 0.38, 0.022, 0.15, cx + 0.05, 1.14, cz + 0.16, 0);
        B.box("white", 0.2, 0.03, 0.28, cx - 0.55, 1.145, cz + 0.12, 0);
        taskChair(B, cx + 0.55, cz + 1.15, 0);
      }

      /* entrance portal on the south wall: glass leaves, frame, sign.
         The pieces in the doorway plane (leaves, mullion, pulls) are the
         door's own visual — they draw but never collide, so the walker
         can always come in through the declared entrance. */
      const ex = rect.x1 + (rect.x2 - rect.x1) * 0.5;
      const ez = rect.z2 - 0.12;
      B.box("sign", 5.6, 0.28, 0.22, ex, 2.52, ez, 0); // header beam
      B.box("signLit", 3.2, 0.2, 0.08, ex, 2.52, ez - 0.13, 0); // lit sign band
      B.box("metal", 0.14, 2.3, 0.2, ex - 2.72, 1.45, ez, 0); // jambs
      B.box("metal", 0.14, 2.3, 0.2, ex + 2.72, 1.45, ez, 0);
      B.box("metal", 0.14, 2.3, 0.16, ex, 1.45, ez, 0, false); // mullion
      B.box("glass", 2.55, 2.15, 0.05, ex - 1.36, 1.42, ez, 0, false); // leaves
      B.box("glass", 2.55, 2.15, 0.05, ex + 1.36, 1.42, ez, 0, false);
      B.box("metal", 0.06, 0.95, 0.1, ex - 0.18, 1.15, ez - 0.1, 0, false); // pulls
      B.box("metal", 0.06, 0.95, 0.1, ex + 0.18, 1.15, ez - 0.1, 0, false);
      B.box("rug", 4.6, 0.025, 1.5, ex, 0.32, ez + 1.05, 0); // entrance mat

      /* waiting area */
      if (free(rect.x1 + 3.2, rect.z2 - 3.0, 1.5, 0.8, keep))
        sofa(B, rect.x1 + 3.2, rect.z2 - 3.0, Math.PI, 2.4);
      if (free(rect.x1 + 3.2, rect.z2 - 5.8, 1.5, 0.8, keep))
        sofa(B, rect.x1 + 3.2, rect.z2 - 5.8, Math.PI, 2.4);
      if (free(rect.x2 - 3.4, rect.z2 - 3.6, 1.4, 1.4, keep))
        roundTable(B, rect.x2 - 3.4, rect.z2 - 3.6, 0.6, 3, false);
      if (free(rect.x1 + 1.5, rect.z1 + 1.8, 0.6, 0.6, keep))
        plant(B, rect.x1 + 1.5, rect.z1 + 1.8);
      if (free(rect.x2 - 1.5, rect.z1 + 1.8, 0.6, 0.6, keep))
        plant(B, rect.x2 - 1.5, rect.z1 + 1.8);
      if (free(rect.x2 - 1.7, rect.z2 - 1.8, 0.6, 0.6, keep))
        plant(B, rect.x2 - 1.7, rect.z2 - 1.8);
      break;
    }

    case "lobby": {
      // feature seating groups across the open atrium
      const w = rect.x2 - rect.x1,
        d = rect.z2 - rect.z1;
      const cols = Math.max(2, Math.floor(w / 7));
      const rows = Math.max(2, Math.floor(d / 8));
      let k = 0;
      for (let i = 0; i < cols; i++) {
        for (let j = 0; j < rows; j++, k++) {
          const cx = rect.x1 + (w / cols) * (i + 0.5);
          const cz = rect.z1 + (d / rows) * (j + 0.5);
          if (!free(cx, cz, 2.4, 2.4, keep)) continue;
          if (k % 3 === 0) roundTable(B, cx, cz, 0.62, 4, false);
          else if (k % 3 === 1) {
            sofa(B, cx, cz, 0, 2.2);
            sofa(B, cx, cz + 2.0, Math.PI, 2.2);
          } else {
            sofa(B, cx, cz, Math.PI / 2, 2.0);
            plant(B, cx + 2.0, cz);
          }
        }
      }
      const corners = [
        [rect.x1 + 1.5, rect.z1 + 1.5],
        [rect.x2 - 1.5, rect.z1 + 1.5],
        [rect.x1 + 1.5, rect.z2 - 1.5],
        [rect.x2 - 1.5, rect.z2 - 1.5],
      ];
      corners.forEach((p) => {
        if (free(p[0], p[1], 0.6, 0.6, keep)) plant(B, p[0], p[1]);
      });
      break;
    }

    case "collab": {
      const w = rect.x2 - rect.x1,
        d = rect.z2 - rect.z1;
      const cols = Math.max(1, Math.floor(w / 5.2));
      const rows = Math.max(1, Math.floor(d / 5.4));
      let k = 0;
      for (let i = 0; i < cols; i++) {
        for (let j = 0; j < rows; j++, k++) {
          const cx = rect.x1 + (w / cols) * (i + 0.5);
          const cz = rect.z1 + (d / rows) * (j + 0.5);
          if (!free(cx, cz, 2.2, 2.2, keep)) continue;
          if (k % 2 === 0) roundTable(B, cx, cz, 0.68, 5, false);
          else {
            sofa(B, cx, cz, 0, 2.1);
            sofa(B, cx, cz + 1.9, Math.PI, 2.1);
          }
        }
      }
      if (free(rect.x2 - 1.4, rect.z2 - 1.4, 0.6, 0.6, keep))
        plant(B, rect.x2 - 1.4, rect.z2 - 1.4);
      break;
    }

    default:
      break;
  }
}

/* ---------- stairs ---------- */

/**
 * Geometry of the U-shaped flight inside a core rect. Shared by the
 * builder (which draws it) and the walkthrough (which needs to know
 * where the top and bottom of the flight are).
 */
export function stairLayout(rect) {
  const cw = rect.x2 - rect.x1;
  const cd = rect.z2 - rect.z1;
  const pad = 0.34;
  const gap = 0.55;
  const maxW = cw - pad * 2;
  const flightW = Math.max(0.9, Math.min(1.5, (maxW - gap) / 2));
  const totalW = flightW * 2 + gap;
  const cx = (rect.x1 + rect.x2) / 2;
  const cz = (rect.z1 + rect.z2) / 2;

  const steps = 6;
  const rise = 0.17;
  const run = Math.min(0.32, (cd - pad * 2 - 1.1) / (steps * 2));
  const runDepth = run * steps;
  const landD = Math.min(1.1, cd - pad * 2 - runDepth);
  const totalD = runDepth * 2 + landD;

  const zTop = cz - totalD / 2;
  const zLand0 = zTop + runDepth;
  const zLand1 = zLand0 + landD;

  const cxL = cx - totalW / 2 + flightW / 2; // west flight
  const cxR = cx + totalW / 2 - flightW / 2; // east flight

  return {
    cw: cw,
    cd: cd,
    cx: cx,
    cz: cz,
    steps: steps,
    rise: rise,
    run: run,
    runDepth: runDepth,
    landD: landD,
    totalD: totalD,
    totalW: totalW,
    flightW: flightW,
    landH: rise * steps,
    zTop: zTop,
    zLand0: zLand0,
    zLand1: zLand1,
    cxL: cxL,
    cxR: cxR,
    /* foot of the first flight and head of the second — these are the
       two places a walker reaches and can change storey from */
    bottom: { x: cxL, z: zTop + run * 0.6 },
    top: { x: cxR, z: zLand1 - run * (steps - 0.4) },
    mid: { x: cx, z: (zLand0 + zLand1) / 2 },

    /** walkable surface height at (x,z): the flights ramp up so the
     *  camera rises as you climb instead of sliding through the steps */
    heightAt: function (x, z) {
      const landH = rise * steps;
      const w2 = flightW / 2 + 0.12;
      if (Math.abs(x - cxL) <= w2) {
        if (z >= zTop - 0.25 && z <= zLand0 + 0.3) {
          const t = Math.min(
            1,
            Math.max(0, (z - zTop) / Math.max(runDepth, 0.001)),
          );
          return 0.3 + landH * t;
        }
      }
      if (
        z >= zLand0 - 0.3 &&
        z <= zLand1 + 0.3 &&
        Math.abs(x - cx) <= totalW / 2 + 0.12
      ) {
        return 0.3 + landH;
      }
      if (Math.abs(x - cxR) <= w2) {
        const lo = zLand1 - runDepth - 0.3;
        if (z >= lo && z <= zLand1 + 0.3) {
          const t = Math.min(
            1,
            Math.max(0, (zLand1 - z) / Math.max(runDepth, 0.001)),
          );
          return 0.3 + landH + landH * t;
        }
      }
      return 0.3;
    },
  };
}

/**
 * U-shaped stair flight. The geometry is centred inside `rect` and
 * kept at realistic dimensions (1.5 m flights) so it never reaches the
 * enclosing walls — the enclosure itself is built by app.js, which
 * also cuts the doorway.
 */
export function buildStair(B, rect) {
  const L = stairLayout(rect);
  if (L.cw < 2 || L.cd < 2) return;

  const pad = 0.34;
  const totalD = L.totalD,
    totalW = L.totalW;
  const zTop = L.zTop,
    zLand0 = L.zLand0,
    zLand1 = L.zLand1;
  const cxL = L.cxL,
    cxR = L.cxR,
    cx = L.cx;
  const steps = L.steps,
    rise = L.rise,
    run = L.run;
  const landD = L.landD;

  /* flight 1 — climbs toward +z on the west side */
  for (let i = 0; i < steps; i++) {
    const h = rise * (i + 1);
    const z = zTop + run * (i + 0.5);
    B.box("stair", L.flightW, h, run + 0.015, cxL, 0.3 + h / 2, z, 0);
  }
  /* half-landing spanning both flights */
  const landH = rise * steps;
  B.box(
    "stair",
    totalW,
    landH,
    landD,
    cx,
    0.3 + landH / 2,
    (zLand0 + zLand1) / 2,
    0,
  );
  /* flight 2 — climbs back toward -z on the east side */
  for (let i = 0; i < steps; i++) {
    const h = rise * (steps + i + 1);
    const z = zLand1 - run * (i + 0.5);
    B.box("stair", L.flightW, h, run + 0.015, cxR, 0.3 + h / 2, z, 0);
  }
  /* handrails along the open well */
  const railTop = 0.3 + rise * steps * 2 + 0.95;
  const railZ0 = zTop + 0.2;
  const railZ1 = zLand1 - 0.2;
  const railD = Math.max(0.4, railZ1 - railZ0);
  const railMid = (railZ0 + railZ1) / 2;
  B.box(
    "metal",
    0.05,
    0.95,
    railD,
    cxL + L.flightW / 2 + 0.03,
    railTop - 0.48,
    railMid,
    0,
  );
  B.box(
    "metal",
    0.05,
    0.95,
    railD,
    cxR - L.flightW / 2 - 0.03,
    railTop - 0.48,
    railMid,
    0,
  );
}
