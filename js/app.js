/* ============================================================
   Blok Mawar — 3D Floor Plan  (three.js)
   ============================================================ */

import * as THREE from "three";
import { OrbitControls } from "../vendor/OrbitControls.js";
import { RoomEnvironment } from "../vendor/RoomEnvironment.js";
import { FLOORS, TYPE_META } from "./data.js";
import {
  createBuilder,
  furnishRoom,
  buildStair,
  stairLayout,
  accessPoint,
  cctvCam,
  warmUpSurfaceMaterials,
} from "./furniture.js";
import { WalkController } from "./walk.js";
import {
  BATCH_DEFAULT,
  parseBatchVariant,
  createBatchRecorder,
  addBatchedGeometry,
  worldBox,
  translateGeometryWorld,
} from "./batching.js";
import {
  FLOOR_FAMILIES,
  PAVER_PERIOD,
  WALL_PERIOD,
  CEILING_PERIOD,
  applyBoxWorldUV,
  getPaverTexture,
  getFloorFamilyTexture,
  getWallTexture,
  getCeilingTexture,
  getFallbackTexture,
  getOutdoorGroundTexture,
  getMuralTexture,
  setSlideTitle,
  setMaxAnisotropy,
  setSrgbEnabled,
  initAllSurfaceTextures,
  textureStats,
  textureTotalMs,
  isSrgbEnabled,
} from "./textures.js";

/* ---------- dom ---------- */
const stage = document.getElementById("stage");
const stageCanvas = document.getElementById("stageCanvas");
const labelsEl = document.getElementById("labels");
const badgeEl = document.getElementById("stageBadge");
const floorTabsEl = document.getElementById("floorTabs");
const statsBarEl = document.getElementById("statsBar");
const legendEl = document.getElementById("legendItems");
const panelBody = document.getElementById("panelBody");
const sidePanel = document.getElementById("sidePanel");

/* ---------- world mapping ----------
 * Survey coordinates are pixels on the 1376x768 plan drawings.
 * All floors share one global frame so the building never shifts
 * when switching storeys. Building is 70m x 35m per the report.   */

const BOUNDS = (function () {
  let x1 = Infinity,
    y1 = Infinity,
    x2 = -Infinity,
    y2 = -Infinity;
  FLOORS.forEach(function (f) {
    f.rooms.forEach(function (r) {
      x1 = Math.min(x1, r.x[0]);
      y1 = Math.min(y1, r.x[1]);
      x2 = Math.max(x2, r.x[2]);
      y2 = Math.max(y2, r.x[3]);
    });
  });
  return { x1: x1, y1: y1, x2: x2, y2: y2 };
})();

const SX = 70 / (BOUNDS.x2 - BOUNDS.x1); // px -> metres (width)
const SY = 35 / (BOUNDS.y2 - BOUNDS.y1); // px -> metres (depth)

function wx(px) {
  return (px - BOUNDS.x1) * SX - 35;
} // -35 .. +35
function wz(py) {
  return (py - BOUNDS.y1) * SY - 17.5;
} // -17.5 .. +17.5

/* ---------- constants ---------- */
const SLAB_TOP = 0;
const PLATE_H = 0.3;
const WALL_H = 2.4;
const WALL_T = 0.14;
const TOP = PLATE_H + WALL_H; // 2.7
/* Walls are solid to the walker: the doorway cuts apply to the geometry
   AND to the colliders, so every legitimate door stays passable (verified
   across all four floors by tests/test_collision.py). The earlier
   "walker kept getting hemmed in" note applied before the shared-wall
   door merge in buildFloor. */
const WALL_COLLISION = true;
const LABEL_Y = TOP + 0.55;

/* ---------- VIS-01 / SHADOW-01 tuning ---------- */
/* P-11 owner-approved ceiling emissive starting value (was 0.92). */
const CEILING_EMISSIVE = 0.82;
/* VIS-01: one neutral RoomEnvironment PMREM shared by Orbit and Walk.
   The environment provides part of the ambient fill, so the direct
   ambient lights are reduced on the eligible path. The no-environment
   fallback (software / unknown renderer, or PMREM failure) keeps the
   previously verified baseline levels so interiors stay readable —
   never apply the reduced environment values to the fallback path. */
const LIGHT_ENV = {
  hemi: 0.55,
  ambient: 0.1,
  key: 1.35,
  fill: 0.5,
  rim: 0.28,
  walk: 1.9,
};
const LIGHT_NOENV = {
  hemi: 0.85,
  ambient: 0.18,
  key: 1.35,
  fill: 0.5,
  rim: 0.28,
  walk: 2.1,
};
/* SHADOW-01: measured light-space coverage of the 70×35 m building, its
   slab and a 2 m ground ring is 79.91 × 65.82 m (slab+walls 74.29 ×
   63.25 m); the historical proposed 84 × 60 m box does not cover the
   light-space height. 82 × 69 m is the smallest safe box with ≥1 m
   margin around the full footprint, walls and 2 m shadow ring. */
const SHADOW_BOUNDS = { left: -41, right: 41, top: 34.5, bottom: -34.5 };

/* ---------- VIS-02 init configuration (P-9 / P-8) ----------
   Read once at load; separate from the production UI:
     default   -> Variant B: opaque orbit floor plates (transparent:false,
                  opacity 1.0). Owner-selected P-9 / P-O2 default.
     ?plate=A  -> retained diagnostic override for the legacy transparent
                  Variant A path (transparent, opacity 0.92) used by tests.
     ?srgb=off -> disables sRGB tagging on procedural colour textures
                  (P-8 isolated before/after evidence only; default on)
   sRGB stays enabled by default. */
const DIAG = (function () {
  let plateVariant = "B";
  let srgb = true;
  let batch = BATCH_DEFAULT;
  let batchRaw = null;
  try {
    const q = new URLSearchParams(location.search);
    const p = (q.get("plate") || "").toLowerCase();
    if (p === "a" || p === "transparent" || p === "0.92") {
      plateVariant = "A";
    } else if (p === "b" || p === "opaque" || p === "1.0" || p === "1") {
      plateVariant = "B";
    }
    if (q.get("srgb") === "off" || q.get("srgb") === "0") srgb = false;
    /* PERF-10: ?batch=off|floor|zone, read once at init.
       Owner-approved default = Variant B ("floor"): plain URL and a missing
       parameter use whole-floor batching. ?batch=off keeps Variant A as the
       explicit rollback/control; ?batch=zone selects Variant C; unrecognised
       values conservatively fall back to Variant A. */
    batchRaw = q.get("batch");
    batch = parseBatchVariant(batchRaw);
  } catch (_) {}
  return {
    plateVariant: plateVariant,
    srgb: srgb,
    batch: batch,
    batchRaw: batchRaw,
  };
})();
const PLATE_VARIANT = DIAG.plateVariant;
/* PERF-10: variant B ("floor") is the production default (whole-floor
   batching), C ("zone") is the spatial-zone diagnostic alternative, and
   A ("off") is the unmodified accepted geometry control/rollback path. */
const BATCH_VARIANT = DIAG.batch;
const BATCH = createBatchRecorder(BATCH_VARIANT);
let TEXTURE_INIT_MS = 0;

/* ---------- three basics ---------- */
let renderer, scene, camera, controls, raycaster;
const mouse = new THREE.Vector2();
let floorGroup = null;
let CURRENT_FLOOR_BATCH = null; // PERF-10 floor-build batching context
let pickMeshes = [];
let roomObjs = {}; // id -> { plate, volume, edges, walls, label, color }
let hoveredId = null;
let activeId = null;
let currentFloor = FLOORS[0];
let webglOk = true;
let ceilingMesh = null; // shown only while walking inside
let skyTexture = null; // natural daylight skybox, walk mode only
let outdoorGroup = null; // ground + skyline outside, walk mode only
let walkLight = null;
let walk = null; // first-person controller
let mode = "orbit"; // "orbit" | "walk"
let envTarget = null; // kept PMREM render target (session-long)
const ENV_STATE = {
  eligible: false,
  software: false,
  reason: "not evaluated",
  rendererName: null,
  vendorName: null,
  webgl2: false,
  generated: false,
  pmremRuns: 0,
  generationCount: 0,
  initMs: 0,
  backend: "none",
  lighting: "no-env",
  textureUuid: null,
  initError: null,
};

/* ---------- textures (VIS-02: cached procedural families) ---------- */

function getFloorTexture() {
  return getPaverTexture();
}

/* mural textures are cached per seed in textures.js (sRGB tagged, P-8) */
function muralTex(seed) {
  return getMuralTexture(seed);
}

/** A natural daylight skybox (equirectangular) for the Malaysian campus:
 *  soft daylight-blue zenith fading to a pale hazy horizon, muted ground
 *  haze below, a restrained high sun glow and soft white cloud streaks —
 *  no sunset orange/purple, no image assets. Because it is mapped to the
 *  world, the daylight reads correctly whichever way you face. */
function makeSkyTexture() {
  const W = 1024,
    H = 512;
  const c = document.createElement("canvas");
  c.width = W;
  c.height = H;
  const g = c.getContext("2d");
  const rnd = (n) => {
    const x = Math.sin(97.13 + n * 41.7) * 43758.5453;
    return x - Math.floor(x);
  };

  /* vertical gradient: top = up (zenith), middle = horizon, bottom = down */
  const grad = g.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0.0, "#7aa7d4"); // zenith — soft daylight blue
  grad.addColorStop(0.18, "#8fb5dc");
  grad.addColorStop(0.34, "#b4d0e6");
  grad.addColorStop(0.44, "#d4e2ed");
  grad.addColorStop(0.5, "#e8eef2"); // pale hazy horizon
  grad.addColorStop(0.55, "#dde2e0"); // below-horizon haze
  grad.addColorStop(0.7, "#b9c0b6");
  grad.addColorStop(1.0, "#8d968a"); // muted ground haze (nadir)
  g.fillStyle = grad;
  g.fillRect(0, 0, W, H);

  /* restrained high daylight sun glow (no low orange sun) */
  const sunX = W * 0.68,
    sunY = H * 0.2;
  const rg = g.createRadialGradient(sunX, sunY, 6, sunX, sunY, 150);
  rg.addColorStop(0, "rgba(255,253,246,0.6)");
  rg.addColorStop(0.18, "rgba(255,252,242,0.28)");
  rg.addColorStop(0.5, "rgba(255,251,240,0.08)");
  rg.addColorStop(1, "rgba(255,251,240,0)");
  g.fillStyle = rg;
  g.fillRect(sunX - 170, sunY - 170, 340, 340);
  /* soft sun disc */
  g.fillStyle = "rgba(255,254,248,0.72)";
  g.beginPath();
  g.arc(sunX, sunY, 20, 0, 6.284);
  g.fill();

  /* soft neutral-white cloud streaks, wrapped across the seam */
  for (let i = 0; i < 16; i++) {
    const y = H * (0.24 + rnd(i + 11) * 0.22);
    const w = 100 + rnd(i + 3) * 300;
    const h = 6 + rnd(i + 5) * 20;
    const x = rnd(i + 21) * W;
    const tint = ["#ffffff", "#f5f8fb", "#e9eff5"][i % 3];
    g.globalAlpha = 0.16 + rnd(i + 7) * 0.22;
    g.fillStyle = tint;
    for (let k = -1; k <= 1; k++) {
      g.beginPath();
      g.ellipse(x + k * W, y, w, h, 0, 0, 6.284);
      g.fill();
    }
  }
  g.globalAlpha = 1;

  const t = new THREE.CanvasTexture(c);
  t.mapping = THREE.EquirectangularReflectionMapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/** ground and distant skyline seen through the glazing — walk mode only */
function makeOutdoor() {
  const grp = new THREE.Group();

  /* neutral daylight campus ground (geometry unchanged) */
  const groundTex = getOutdoorGroundTexture();

  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(620, 620),
    new THREE.MeshStandardMaterial({
      color: 0xffffff,
      map: groundTex,
      roughness: 1.0,
      metalness: 0,
      envMapIntensity: 0.3,
    }),
  );
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -0.12;
  ground.receiveShadow = true;
  grp.add(ground);

  /* a low distant skyline in soft daylight haze (geometry unchanged) */
  const silhMat = new THREE.MeshBasicMaterial({ color: 0x8794a6 });
  if (BATCH_VARIANT === "off") {
    for (let i = 0; i < 26; i++) {
      const ang = (i / 26) * Math.PI * 2;
      const r = 150 + (i % 3) * 22;
      const w = 14 + (i % 5) * 9;
      const h = 16 + ((i * 7) % 40);
      const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), silhMat);
      b.position.set(Math.cos(ang) * r, h / 2 - 0.1, Math.sin(ang) * r);
      grp.add(b);
    }
  } else {
    /* PERF-10: floor -> one merged skyline; zone -> 8 angular sectors
       merged separately so walk views keep useful frustum culling. */
    const t0 = BATCH.mergeMs;
    const zones = new Map();
    const sectorArc = (Math.PI * 2) / 8;
    for (let i = 0; i < 26; i++) {
      const ang = (i / 26) * Math.PI * 2;
      const r = 150 + (i % 3) * 22;
      const w = 14 + (i % 5) * 9;
      const h = 16 + ((i * 7) % 40);
      const x = Math.cos(ang) * r;
      const z = Math.sin(ang) * r;
      const key =
        BATCH_VARIANT === "floor"
          ? "floor"
          : "sector-" + (Math.floor(ang / sectorArc) % 8);
      if (!zones.has(key)) zones.set(key, []);
      zones.get(key).push(worldBox(w, h, w, x, h / 2 - 0.1, z));
    }
    const zoneKeys = [];
    zones.forEach(function (geoms, key) {
      zoneKeys.push(key);
      addBatchedGeometry(grp, geoms, silhMat, {
        castShadow: false,
        receiveShadow: false,
        keepMat: true,
        name: "skyline-" + key,
        recorder: BATCH,
        userData: {
          batchGroup: "outdoor-skyline",
          batchZone: key,
          sourceCount: geoms.length,
        },
      });
    });
    BATCH.outdoor.skylineMeshes = zoneKeys.length;
    BATCH.outdoor.zones = zoneKeys.sort();
    BATCH.outdoor.mergeMs = +(BATCH.mergeMs - t0).toFixed(3);
  }

  grp.visible = false;
  return grp;
}

/* ---------- VIS-01: renderer eligibility + one-time neutral PMREM ---------- */
/* P-7 lightweight adaptive path: only a reliably identified hardware
   (WebGL2) renderer gets the PMREM environment. Confirmed software
   renderers (SwiftShader/llvmpipe/…), unavailable identification or
   unrecognised strings skip it conservatively and use the verified
   no-environment lighting levels. No new 2D fallback is introduced here —
   the existing genuine WebGL-failure fallback is untouched. */
const SOFTWARE_RENDERER_RE =
  /swiftshader|llvmpipe|softpipe|lavapipe|software|mesa offscreen|basic render driver|microsoft basic/i;
const HARDWARE_RENDERER_RE =
  /nvidia|geforce|quadro|rtx|gtx|radeon|\bamd\b|intel|iris|uhd|\bhd graphics\b|apple|mali|adreno|powervr|qualcomm|\barc\b/i;

function detectGpu() {
  let rendererName = null,
    vendorName = null,
    probeError = null;
  try {
    const gl = renderer.getContext();
    const ext =
      gl && gl.getExtension
        ? gl.getExtension("WEBGL_debug_renderer_info")
        : null;
    if (!ext) {
      probeError = "WEBGL_debug_renderer_info unavailable";
    } else {
      rendererName = gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || null;
      vendorName = gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) || null;
    }
  } catch (e) {
    probeError = String(e);
  }
  const combined = ((vendorName || "") + " " + (rendererName || "")).trim();
  const webgl2 = !!(renderer.capabilities && renderer.capabilities.isWebGL2);
  let eligible = false,
    software = false,
    reason = "";
  if (combined && SOFTWARE_RENDERER_RE.test(combined)) {
    software = true;
    reason = "software renderer";
  } else if (!rendererName) {
    reason = "renderer identification unavailable";
  } else if (!HARDWARE_RENDERER_RE.test(combined)) {
    reason = "unrecognised renderer (conservative skip)";
  } else if (!webgl2) {
    reason = "WebGL2 unavailable";
  } else {
    eligible = true;
    reason = "hardware renderer";
  }
  return {
    rendererName: rendererName,
    vendorName: vendorName,
    webgl2: webgl2,
    software: software,
    eligible: eligible,
    reason: reason,
    probeError: probeError,
  };
}

function walkLightIntensity() {
  return ENV_STATE.lighting === "env" ? LIGHT_ENV.walk : LIGHT_NOENV.walk;
}

function setupEnvironment() {
  const t0 = performance.now();
  const gpu = detectGpu();
  ENV_STATE.rendererName = gpu.rendererName;
  ENV_STATE.vendorName = gpu.vendorName;
  ENV_STATE.webgl2 = gpu.webgl2;
  ENV_STATE.software = gpu.software;
  ENV_STATE.eligible = gpu.eligible;
  ENV_STATE.reason = gpu.probeError
    ? gpu.reason + " (" + gpu.probeError + ")"
    : gpu.reason;

  if (gpu.eligible) {
    let roomEnv = null,
      pmrem = null;
    ENV_STATE.pmremRuns++;
    try {
      pmrem = new THREE.PMREMGenerator(renderer);
      roomEnv = new RoomEnvironment(renderer);
      const target = pmrem.fromScene(roomEnv, 0.04);
      envTarget = target;
      scene.environment = target.texture;
      ENV_STATE.generated = true;
      ENV_STATE.generationCount++;
      ENV_STATE.backend = "room-environment";
      ENV_STATE.lighting = "env";
      ENV_STATE.textureUuid = target.texture.uuid;
    } catch (e) {
      ENV_STATE.generated = false;
      ENV_STATE.backend = "none";
      ENV_STATE.lighting = "no-env";
      ENV_STATE.reason = "PMREM generation failed";
      ENV_STATE.initError = String(e);
      if (envTarget) {
        try {
          envTarget.dispose();
        } catch (_) {}
        envTarget = null;
      }
      scene.environment = null;
      ENV_STATE.textureUuid = null;
    } finally {
      /* temporary initialization resources: the room scene and the PMREM
         generator are disposed once the environment target exists */
      if (roomEnv && roomEnv.dispose) {
        try {
          roomEnv.dispose();
        } catch (_) {}
      }
      if (pmrem) {
        try {
          pmrem.dispose();
        } catch (_) {}
      }
    }
  } else {
    ENV_STATE.generated = false;
    ENV_STATE.backend = "none";
    ENV_STATE.lighting = "no-env";
    ENV_STATE.textureUuid = null;
  }
  ENV_STATE.initMs = +(performance.now() - t0).toFixed(2);
}

function initGL() {
  try {
    renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      powerPreference: "high-performance",
    });
  } catch (e) {
    webglOk = false;
    showFallback();
    return false;
  }
  if (!renderer.getContext()) {
    webglOk = false;
    showFallback();
    return false;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(stage.clientWidth, stage.clientHeight);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.02;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  /* static scene: render the shadow map once per scene change, not every
     frame — invalidateShadows() flags those changes (PERF-03) */
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;
  stageCanvas.appendChild(renderer.domElement);

  /* VIS-02C: clamp anisotropy to the actual renderer capability and
     generate every procedural colour texture once, under the loading
     state, before any floor is built. P-8 diagnostic: ?srgb=off skips
     the sRGB tag on procedural colour textures (default: on). */
  setMaxAnisotropy(
    renderer.capabilities && renderer.capabilities.getMaxAnisotropy
      ? renderer.capabilities.getMaxAnisotropy()
      : 1,
  );
  setSrgbEnabled(DIAG.srgb);
  const seminarRoom = FLOORS.reduce(function (a, f) {
    return a.concat(f.rooms);
  }, []).find(function (r) {
    return r.id === "f-seminar";
  });
  if (seminarRoom) setSlideTitle(seminarRoom.name);
  TEXTURE_INIT_MS = initAllSurfaceTextures();

  scene = new THREE.Scene();

  /* VIS-01: one neutral RoomEnvironment PMREM shared by both modes; the
     environment state is fixed once here and never toggled in setMode or
     buildFloor (no runtime shader recompiles on interaction) */
  setupEnvironment();
  const L = ENV_STATE.lighting === "env" ? LIGHT_ENV : LIGHT_NOENV;

  camera = new THREE.PerspectiveCamera(
    42,
    stage.clientWidth / stage.clientHeight,
    0.5,
    600,
  );
  camera.position.set(44, 62, 52);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.07;
  controls.minDistance = 16;
  controls.maxDistance = 150;
  controls.maxPolarAngle = Math.PI / 2 - 0.07; // stay above the floor
  controls.target.set(0, 1.4, 0);
  controls.autoRotateSpeed = 0.7;
  controls.update();
  controls.addEventListener("change", requestRender); // orbit input (PERF-04)

  raycaster = new THREE.Raycaster();

  /* lights — fixed count (6): a neutral key that casts shadows, a cool
     fill, a gentle rim, hemisphere/ambient fill (reduced when the PMREM
     environment is active), and the walk follower light */
  scene.add(new THREE.HemisphereLight(0xdceaff, 0x4a5568, L.hemi));
  scene.add(new THREE.AmbientLight(0xffffff, L.ambient));

  const key = new THREE.DirectionalLight(0xfff4e2, L.key);
  key.position.set(58, 88, 46);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  /* SHADOW-01: measured smallest safe 82×69 m light-space box */
  key.shadow.camera.left = SHADOW_BOUNDS.left;
  key.shadow.camera.right = SHADOW_BOUNDS.right;
  key.shadow.camera.top = SHADOW_BOUNDS.top;
  key.shadow.camera.bottom = SHADOW_BOUNDS.bottom;
  key.shadow.camera.near = 1;
  key.shadow.camera.far = 260;
  key.shadow.bias = -0.0007;
  key.shadow.normalBias = 0.022;
  scene.add(key);
  scene.add(key.target);

  const fill = new THREE.DirectionalLight(0x9dc4ff, L.fill);
  fill.position.set(-52, 34, -42);
  scene.add(fill);

  const rim = new THREE.DirectionalLight(0xcfe4ff, L.rim);
  rim.position.set(-18, 26, 58);
  scene.add(rim);

  /* base slab under the whole footprint — tiled so the floor reads as
     a real surface rather than a flat colour. Uses the cached paver
     texture (no duplicate canvas generation) with world-scale UVs. */
  const slabW = 70 + 2.4;
  const slabD = 35 + 2.4;
  const slabGeo = new THREE.BoxGeometry(slabW, 0.5, slabD);
  applyBoxWorldUV(slabGeo, slabW, 0.5, slabD, PAVER_PERIOD);
  const slab = new THREE.Mesh(
    slabGeo,
    new THREE.MeshStandardMaterial({
      color: 0xd7dde6,
      roughness: 0.92,
      metalness: 0.03,
      map: getFloorTexture(),
      envMapIntensity: 0.4,
    }),
  );
  slab.position.y = -0.25;
  slab.receiveShadow = true;
  scene.add(slab);

  /* subtle ground grid */
  const grid = new THREE.GridHelper(160, 32, 0xc9d0da, 0xe3e7ed);
  grid.material.transparent = true;
  grid.material.opacity = 0.7;
  grid.position.y = -0.5;
  scene.add(grid);

  /* thin outline of the building footprint */
  const foot = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(70, 0.02, 35)),
    new THREE.LineBasicMaterial({
      color: 0x8a93a1,
      transparent: true,
      opacity: 0.8,
    }),
  );
  foot.position.y = SLAB_TOP + 0.02;
  scene.add(foot);

  /* ceiling — visible only while walking inside so the orbit view
     of the floor plan stays open from above. Unlit slab plus a grid of
     recessed light panels, so the interior reads as a real ceiling */
  ceilingMesh = new THREE.Group();

  const ceilGeo = new THREE.BoxGeometry(70 + 2.4, 0.18, 35 + 2.4);
  applyBoxWorldUV(ceilGeo, 70 + 2.4, 0.18, 35 + 2.4, CEILING_PERIOD);
  const ceilSlab = new THREE.Mesh(
    ceilGeo,
    new THREE.MeshStandardMaterial({
      color: 0xf2f6fb,
      roughness: 0.95,
      metalness: 0.0,
      emissive: 0xc3d2e6,
      emissiveIntensity: CEILING_EMISSIVE, // P-11 owner-approved 0.82 (was 0.92)
      map: getCeilingTexture(),
      envMapIntensity: 0.3,
    }),
  );
  ceilSlab.position.y = TOP + 0.09;
  ceilSlab.receiveShadow = true;
  ceilingMesh.add(ceilSlab);

  /* recessed luminaires */
  const panelMat = new THREE.MeshStandardMaterial({
    color: 0xfff6e4,
    emissive: 0xfff0d2,
    emissiveIntensity: 1.15,
    roughness: 0.45,
    metalness: 0.0,
    envMapIntensity: 0.4,
  });
  const trimMat = new THREE.MeshStandardMaterial({
    color: 0xc3ccd8,
    roughness: 0.6,
    metalness: 0.1,
    envMapIntensity: 0.3,
  });
  if (BATCH_VARIANT === "off") {
    const panelGeo = new THREE.BoxGeometry(2.2, 0.07, 1.05);
    const trimGeo = new THREE.BoxGeometry(2.5, 0.06, 1.32);
    for (let ix = -3; ix <= 3; ix++) {
      for (let iz = -1; iz <= 1; iz++) {
        const x = ix * 9.2;
        const z = iz * 10.4;
        const trim = new THREE.Mesh(trimGeo, trimMat);
        trim.position.set(x, TOP + 0.02, z);
        ceilingMesh.add(trim);
        const panel = new THREE.Mesh(panelGeo, panelMat);
        panel.position.set(x, TOP - 0.01, z);
        ceilingMesh.add(panel);
      }
    }
  } else {
    /* PERF-10: floor -> all 21 trims / 21 panels merged into 2 meshes;
       zone -> merged per spatial quadrant (4 zones) keeping culling
       granularity. Geometry, positions, materials and flags unchanged. */
    const t0 = BATCH.mergeMs;
    const trimZones = new Map();
    const panelZones = new Map();
    for (let ix = -3; ix <= 3; ix++) {
      for (let iz = -1; iz <= 1; iz++) {
        const x = ix * 9.2;
        const z = iz * 10.4;
        let key = "floor";
        if (BATCH_VARIANT === "zone") {
          const xb = x < 0 ? "w" : "e";
          const zb = z < 0 ? "n" : "s";
          key = xb + zb;
        }
        if (!trimZones.has(key)) trimZones.set(key, []);
        if (!panelZones.has(key)) panelZones.set(key, []);
        trimZones.get(key).push(worldBox(2.5, 0.06, 1.32, x, TOP + 0.02, z));
        panelZones.get(key).push(worldBox(2.2, 0.07, 1.05, x, TOP - 0.01, z));
      }
    }
    const zoneKeys = [];
    trimZones.forEach(function (geoms, key) {
      zoneKeys.push(key);
      addBatchedGeometry(ceilingMesh, geoms, trimMat, {
        castShadow: false,
        receiveShadow: false,
        keepMat: true,
        name: "ceiling-trim-" + key,
        recorder: BATCH,
        userData: {
          batchGroup: "ceiling-trim",
          batchZone: key,
          sourceCount: geoms.length,
        },
      });
    });
    panelZones.forEach(function (geoms, key) {
      addBatchedGeometry(ceilingMesh, geoms, panelMat, {
        castShadow: false,
        receiveShadow: false,
        keepMat: true,
        name: "ceiling-panel-" + key,
        recorder: BATCH,
        userData: {
          batchGroup: "ceiling-panel",
          batchZone: key,
          sourceCount: geoms.length,
        },
      });
    });
    BATCH.ceiling.trimMeshes = trimZones.size;
    BATCH.ceiling.panelMeshes = panelZones.size;
    BATCH.ceiling.zones = zoneKeys.sort();
    BATCH.ceiling.mergeMs = +(BATCH.mergeMs - t0).toFixed(3);
  }

  ceilingMesh.visible = false;
  scene.add(ceilingMesh);

  /* natural daylight sky, visible through the glazing outside — this is
     background presentation only, kept separate from environment lighting */
  skyTexture = makeSkyTexture();
  scene.background = null;
  outdoorGroup = makeOutdoor();
  scene.add(outdoorGroup);

  /* soft light that travels with the walker, so interiors read well
     even with the ceiling closed overhead */
  walkLight = new THREE.PointLight(0xfff2e2, 0, 46, 1.15);
  walkLight.position.set(0, TOP - 0.35, 0);
  scene.add(walkLight);

  return true;
}

function showFallback() {
  stage.innerHTML =
    '<div class="stage-fallback"><div><b>3D view unavailable</b>' +
    "This browser could not start WebGL, so the interactive 3D walkthrough is unavailable " +
    "here. The floor tabs above still switch storeys and update the per-floor totals in " +
    "the stats bar.</div></div>";
}

/* ---------- geometry builders ---------- */

/* Cut doorways out of a wall run.
 * `axis` runs from `a` to `b`; doors are [pos, width] in world units. */
function wallSegments(a, b, doors) {
  const cuts = [];
  (doors || []).forEach(function (d) {
    const c = a + (b - a) * d[0];
    const half = (d[1] || 1.5) / 2;
    cuts.push([c - half, c + half]);
  });
  cuts.sort(function (p, q) {
    return p[0] - q[0];
  });

  const out = [];
  let cur = a;
  cuts.forEach(function (c) {
    if (c[1] <= cur) return;
    if (c[0] > cur) out.push([cur, Math.min(c[0], b)]);
    cur = Math.max(cur, c[1]);
  });
  if (cur < b) out.push([cur, b]);
  return out.filter(function (s) {
    return s[1] - s[0] > 0.18;
  });
}

/* Build the four perimeter walls of a rect, minus any doorways.
 * doors: { n:[[frac,width]], s:[...], e:[...], w:[...] }
 * Returns the wall AABBs so the walkthrough can collide with them. */
function buildWalls(group, rect, doors, mat, wallGeoms) {
  const x1 = rect.x1,
    z1 = rect.z1,
    x2 = rect.x2,
    z2 = rect.z2;
  const w = x2 - x1,
    d = z2 - z1;
  const hy = PLATE_H + WALL_H / 2;
  const T = WALL_T;
  const colliders = [];

  function doorList(side) {
    return ((doors && doors[side]) || []).map(function (t) {
      return [t[0], t[1]];
    });
  }

  /* PERF-10: colliders and world-scale UVs are always built exactly as
     before; only the visual mesh creation differs in batch modes. When
     `wallGeoms` is supplied the box geometry is translated to world
     space and collected for merging instead of adding a Mesh. */
  function addWall(geo, x, y, z) {
    if (wallGeoms) {
      translateGeometryWorld(geo, x, y, z);
      wallGeoms.push(geo);
      return;
    }
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x, y, z);
    m.userData.keepMat = true;
    m.castShadow = true;
    m.receiveShadow = true;
    group.add(m);
  }

  /* north / south run along x */
  [
    ["n", z1 + T / 2],
    ["s", z2 - T / 2],
  ].forEach(function (pair) {
    const side = pair[0],
      z = pair[1];
    wallSegments(x1, x2, doorList(side)).forEach(function (s) {
      const len = s[1] - s[0];
      const geo = new THREE.BoxGeometry(len, WALL_H, T);
      applyBoxWorldUV(geo, len, WALL_H, T, WALL_PERIOD);
      addWall(geo, (s[0] + s[1]) / 2, hy, z);
      if (WALL_COLLISION)
        colliders.push({
          x1: s[0],
          z1: z - T / 2,
          x2: s[1],
          z2: z + T / 2,
        });
    });
  });

  /* west / east run along z */
  [
    ["w", x1 + T / 2],
    ["e", x2 - T / 2],
  ].forEach(function (pair) {
    const side = pair[0],
      x = pair[1];
    wallSegments(z1, z2, doorList(side)).forEach(function (s) {
      const len = s[1] - s[0];
      const geo = new THREE.BoxGeometry(T, WALL_H, len);
      applyBoxWorldUV(geo, T, WALL_H, len, WALL_PERIOD);
      addWall(geo, x, hy, (s[0] + s[1]) / 2);
      if (WALL_COLLISION)
        colliders.push({
          x1: x - T / 2,
          z1: s[0],
          x2: x + T / 2,
          z2: s[1],
        });
    });
  });

  return colliders;
}

/* A coloured band running along the wall, and a couple of mural panels.
   Purely visual — walls do not collide, so nothing here blocks walking. */

const ACCENT_MATS = {};
function accentMat(hex) {
  if (!ACCENT_MATS[hex]) {
    ACCENT_MATS[hex] = new THREE.MeshBasicMaterial({
      color: hex,
      transparent: true,
      opacity: 0.62,
    });
  }
  return ACCENT_MATS[hex];
}

function buildWallAccents(group, rect, doors, color) {
  const x1 = rect.x1,
    z1 = rect.z1,
    x2 = rect.x2,
    z2 = rect.z2;
  const T = WALL_T;
  const y = PLATE_H + WALL_H * 0.72;
  const th = WALL_H * 0.13;
  const mat = accentMat(color);
  let count = 0;

  function doorList(side) {
    return ((doors && doors[side]) || []).map(function (t) {
      return [t[0], t[1]];
    });
  }
  /* PERF-10: transparent accent bands are deliberately left unbatched in
     every variant. Merging them changed three.js transparent sort order
     where bands of adjacent rooms/jambs overlap, which altered blended
     colours in matched captures (see evidence session04c parity).
     Keeping the original meshes preserves the accepted appearance. */
  function add(x, y0, z, w, d) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, th, d), mat);
    m.position.set(x, y, z);
    m.userData.keepMat = true; // shared ACCENT_MATS — never dispose (PERF-05)
    group.add(m);
    count++;
  }
  /* The band runs from the shared wall boundary to 0.0175 m past the
     room-facing face. The old T+0.035 band, centred on the wall
     centreline, poked 0.0175 m into the neighbour's wall — and the two
     rooms' bands then overlapped by 0.035 m with coplanar top faces and
     different colours, which z-fought in orbit. Ending exactly at the
     boundary keeps the visible room-side protrusion unchanged. */
  const bandD = T + 0.0175;
  const bandOff = bandD / 2 - T / 2;
  [
    ["n", z1 + T / 2 + bandOff],
    ["s", z2 - T / 2 - bandOff],
  ].forEach(function (pair) {
    wallSegments(x1, x2, doorList(pair[0])).forEach(function (sg) {
      add((sg[0] + sg[1]) / 2, y, pair[1], sg[1] - sg[0], bandD);
    });
  });
  [
    ["w", x1 + T / 2 + bandOff],
    ["e", x2 - T / 2 - bandOff],
  ].forEach(function (pair) {
    wallSegments(z1, z2, doorList(pair[0])).forEach(function (sg) {
      add(pair[1], y, (sg[0] + sg[1]) / 2, bandD, sg[1] - sg[0]);
    });
  });
  return count;
}

/* mural materials are shared per seed and never disposed (PERF-05) */
const MURAL_MATS = {};
function muralMat(seed) {
  if (!MURAL_MATS[seed]) {
    MURAL_MATS[seed] = new THREE.MeshBasicMaterial({ map: muralTex(seed) });
  }
  return MURAL_MATS[seed];
}
let MURAL_FRAME_MAT = null;
function muralFrameMat() {
  if (!MURAL_FRAME_MAT) {
    MURAL_FRAME_MAT = new THREE.MeshBasicMaterial({ color: 0x2b3646 });
  }
  return MURAL_FRAME_MAT;
}

/** one or two art panels mounted on the longest clear wall */
function mountMurals(group, rect, doors, seed) {
  const w = rect.x2 - rect.x1,
    d = rect.z2 - rect.z1;
  const alongX = w >= d;
  const span = alongX ? w : d;
  const wall = alongX ? "n" : "w";

  /* door intervals along this wall, in wall-length coords (0..span) */
  const wallDoors = (doors && doors[wall]) || [];
  const busy = wallDoors
    .map(function (dd) {
      const frac = dd[0],
        dw = dd[1] || 3.2;
      const c = frac * span; // door centre along the wall
      return [c - dw / 2 - 0.6, c + dw / 2 + 0.6]; // generous margin
    })
    .sort(function (a, b) {
      return a[0] - b[0];
    });

  /* free stretches of wall between the doorways */
  const free = [];
  let cursor = 0.6;
  busy.forEach(function (iv) {
    if (iv[0] > cursor) free.push([cursor, iv[0]]);
    cursor = Math.max(cursor, iv[1]);
  });
  if (cursor < span - 0.6) free.push([cursor, span - 0.6]);

  /* one painting centred in each roomy free stretch — never on a door */
  let idx = 0;
  free.forEach(function (seg) {
    const segLen = seg[1] - seg[0];
    if (segLen < 3.4) return; // too small for art
    const panel = Math.min(6.2, segLen * 0.62);
    const mid = (seg[0] + seg[1]) / 2;
    const px = alongX ? rect.x1 + mid : rect.x1 + 0.14;
    const pz = alongX ? rect.z1 + 0.14 : rect.z1 + mid;

    const geo = new THREE.BoxGeometry(
      alongX ? panel : 0.08,
      1.35,
      alongX ? 0.08 : panel,
    );
    const m = new THREE.Mesh(geo, muralMat(seed + idx));
    m.userData.keepMat = true; // cached material — never dispose (PERF-05)
    m.position.set(px, 1.72, pz);
    group.add(m);

    /* slim frame */
    const f = new THREE.Mesh(
      new THREE.BoxGeometry(
        alongX ? panel + 0.12 : 0.05,
        1.47,
        alongX ? 0.05 : panel + 0.12,
      ),
      muralFrameMat(),
    );
    f.userData.keepMat = true;
    f.position.set(
      alongX ? px : px + (wall === "w" ? -0.035 : 0.035),
      1.72,
      alongX ? pz - 0.035 : pz,
    );
    group.add(f);
    idx++;
  });
}

/* Shared wall material — created once, never disposed. Opaque keeps the
 * walls out of three.js's transparent two-pass path (PERF-02). DoubleSide
 * is kept for the walkthrough: walls do not collide, so the camera can
 * cross a 0.14 m wall slab, and a front-side-only box would vanish for the
 * crossing frames. For closed boxes the extra back faces are depth-occluded
 * in orbit, so the draw count and the approved look are unchanged. */
let WALL_MAT = null;
function wallMat() {
  if (!WALL_MAT) {
    WALL_MAT = new THREE.MeshStandardMaterial({
      color: 0xf2f5fa,
      roughness: 0.66,
      metalness: 0.03,
      side: THREE.DoubleSide,
      /* VIS-02B/C: the map slot stays occupied in both modes (neutral
         fallback in Orbit, subtle wall plaster in Walk) so no shader
         variant is created at runtime and no needsUpdate is needed. */
      map: getFallbackTexture(),
      envMapIntensity: 0.55,
    });
  }
  return WALL_MAT;
}

/* VIS-02B: mode-aware wall finish — Orbit keeps the accepted technical
   white/blue wall colour (neutral fallback map), Walk shows an off-white
   matte academic interior wall (subtle procedural texture). */
function applyWallState(m) {
  if (!WALL_MAT) wallMat();
  if (m === "orbit") {
    WALL_MAT.map = getFallbackTexture();
    WALL_MAT.color.setHex(0xf2f5fa);
    WALL_MAT.roughness = 0.66;
  } else {
    WALL_MAT.map = getWallTexture();
    WALL_MAT.color.setHex(0xede8dc);
    WALL_MAT.roughness = 0.85;
  }
  WALL_MAT.metalness = 0.03;
  WALL_MAT.envMapIntensity = 0.55;
}

/* Doors from the data: [["n", atPlanPx, width], ...]
 * `atPlanPx` is an absolute plan coordinate along the wall — x for n/s,
 * y for e/w — so both rooms sharing a wall open at the same place. */
function parseDoors(list, rect) {
  if (!list) return null;
  const out = {};
  list.forEach(function (d) {
    const side = d[0],
      atPx = d[1],
      w = d[2] || 3.2;
    const isX = side === "n" || side === "s";
    const c = isX ? wx(atPx) : wz(atPx);
    const a = isX ? rect.x1 : rect.z1;
    const b = isX ? rect.x2 : rect.z2;
    const frac = b === a ? 0.5 : (c - a) / (b - a);
    (out[side] = out[side] || []).push([frac, w]);
  });
  return out;
}

/* ---------- VIS-02: floor finish mapping + mode-aware plate materials ---------- */

/* Illustrative architectural finishes (not claims about the surveyed
   building's construction). Room-specific overrides take precedence over
   the room-type fallback so rooms sharing a type can differ. */
const FLOOR_FINISH_OVERRIDES = {
  "g-open": { family: "polished", color: 0xffffff },
  "g-collab": { family: "polished", color: 0xffffff },
  "g-reception": { family: "polished", color: 0xffffff },
  "f-seminar": { family: "carpet", color: 0x6e7480, roughness: 0.97 },
  "f-backstage": { family: "vinyl", color: 0xf1f0ec },
  "t-conf": { family: "wood", color: 0xd8c9b2, roughness: 0.55 },
  "g-noc": { family: "tech", color: 0xffffff },
  "g-mdf": { family: "tech", color: 0xc2c7ce },
  "f-idf": { family: "tech", color: 0xc2c7ce },
  "s-idf": { family: "tech", color: 0xc2c7ce },
  "t-idf": { family: "tech", color: 0xc2c7ce },
};
const TYPE_FINISH_FALLBACK = {
  lab: { family: "vinyl", color: 0xffffff },
  office: { family: "carpet", color: 0x9ea4ad },
  network: { family: "tech", color: 0xc2c7ce },
  hall: { family: "carpet", color: 0x6e7480 },
  common: { family: "polished", color: 0xffffff },
  core: { family: "terrazzo", color: 0xffffff },
};

function makeFloorFinish(family, colorHex, roughnessOverride) {
  const famKey = family in FLOOR_FAMILIES ? family : "vinyl";
  const fam = FLOOR_FAMILIES[famKey];
  return {
    family: famKey,
    label: fam.label,
    period: fam.period,
    tile: fam.tile,
    roughness: roughnessOverride != null ? roughnessOverride : fam.roughness,
    metalness: fam.metalness,
    envMapIntensity: fam.envMapIntensity,
    colorHex: colorHex,
    tint: new THREE.Color(colorHex),
    texture: getFloorFamilyTexture(famKey),
  };
}

function floorFinishFor(room) {
  if (room.furn && room.furn.kind === "stair") {
    return makeFloorFinish("terrazzo", 0xffffff);
  }
  const spec =
    FLOOR_FINISH_OVERRIDES[room.id] ||
    TYPE_FINISH_FALLBACK[room.type] ||
    TYPE_FINISH_FALLBACK.lab;
  return makeFloorFinish(spec.family, spec.color, spec.roughness);
}

/* PERF-05: per-room materials live for the whole session (keyed by floor
 * + room) so switching storeys re-uses them instead of disposing and
 * recompiling the shader programs. Geometry is still rebuilt each switch.
 * VIS-02C: both plate material variants (transparent Orbit A and opaque
 * Walk / Orbit B) are created once with the map slot always occupied;
 * applyPlateState only swaps uniforms/texture binds and the active plate
 * instance on the mesh ? never transparent flags or needsUpdate. */
const ROOM_MATS = {};
function roomMaterials(room, color, finish) {
  const key = currentFloor.id + ":" + room.id;
  let mats = ROOM_MATS[key];
  if (!mats) {
    const basePlate = {
      color: color.clone(),
      roughness: 0.62,
      metalness: 0.05,
      map: getPaverTexture(),
      emissive: color.clone(),
      emissiveIntensity: 0.0,
      envMapIntensity: 0.35,
    };
    const plateA = new THREE.MeshStandardMaterial(
      Object.assign({}, basePlate, { transparent: true, opacity: 0.92 }),
    );
    plateA.userData.surfaceKey = "plateOrbitA";
    const plateOpaque = new THREE.MeshStandardMaterial(
      Object.assign({}, basePlate, { transparent: false, opacity: 1.0 }),
    );
    plateOpaque.userData.surfaceKey = "plateOpaque";
    mats = {
      key: key,
      roomId: room.id,
      typeColor: color.clone(),
      finish: finish,
      plateA: plateA,
      plateOpaque: plateOpaque,
      plate: plateA,
      activePlate: plateA,
      edges: new THREE.LineBasicMaterial({
        color: color.clone(),
        transparent: true,
        opacity: 0.7,
      }),
      volume: new THREE.MeshBasicMaterial({
        color: color.clone(),
        transparent: true,
        opacity: 0.07,
        depthWrite: false,
        side: THREE.DoubleSide,
        forceSinglePass: true, // one pass for the "glass" mass (PERF-02)
      }),
      uvPeriod: PAVER_PERIOD,
      basePlateOpacity: 0.92,
      baseEdgeOpacity: 0.7,
      baseVolOpacity: 0.07,
      mode: "orbit",
    };
    ROOM_MATS[key] = mats;
  }
  return mats;
}

/* One state function for every cached room material. Iterates ALL floors
   (ROOM_MATS is session-global) so a mode/floor flip never leaves a stale
   colour or texture on another storey; updates the current floor's meshes
   and their world-scale plate UVs as well. */
function stylePlateEntry(mats, stateMode, variant) {
  const orbit = stateMode === "orbit";
  const useOpaque = !orbit || variant === "B";
  const activePlate = useOpaque ? mats.plateOpaque : mats.plateA;
  const propMap = orbit ? getPaverTexture() : mats.finish.texture;
  const propColor = orbit ? mats.typeColor : mats.finish.tint;
  const propRoughness = orbit ? 0.62 : mats.finish.roughness;
  const propMetalness = orbit ? 0.05 : mats.finish.metalness;
  const propEnv = orbit ? 0.35 : mats.finish.envMapIntensity;
  const propOpacity = orbit ? (variant === "B" ? 1.0 : 0.92) : 1.0;
  [mats.plateA, mats.plateOpaque].forEach(function (m) {
    m.map = propMap;
    m.color.copy(propColor);
    m.roughness = propRoughness;
    m.metalness = propMetalness;
    m.envMapIntensity = propEnv;
    m.opacity = propOpacity;
    /* Orbit keeps the type-colour selection glow; Walk uses a restrained
       warm-neutral glow so the realistic floor finish is not tinted by
       the room category when the walker stands in a room. */
    if (orbit) m.emissive.copy(mats.typeColor);
    else m.emissive.setHex(0xfff4e8);
    m.emissiveIntensity = 0;
  });
  mats.activePlate = activePlate;
  mats.plate = activePlate;
  mats.mode = stateMode;
  mats.edges.color.set(orbit ? mats.typeColor : 0x8a919c);
  mats.edges.opacity = orbit ? 0.7 : 0.35;
  mats.volume.color.copy(mats.typeColor);
  mats.volume.opacity = 0.07;
  mats.uvPeriod = orbit ? PAVER_PERIOD : mats.finish.period;
  mats.basePlateOpacity = propOpacity;
  mats.baseEdgeOpacity = mats.edges.opacity;
  mats.baseVolOpacity = 0.07;
}

function applyPlateState(stateMode, variant) {
  const m = stateMode || mode;
  const v = variant || PLATE_VARIANT;
  Object.keys(ROOM_MATS).forEach(function (k) {
    stylePlateEntry(ROOM_MATS[k], m, v);
  });
  Object.keys(roomObjs).forEach(function (id) {
    const o = roomObjs[id];
    const mats = ROOM_MATS[currentFloor.id + ":" + id];
    if (!mats) return;
    o.plate.material = mats.activePlate;
    o.plate.userData.finishFamily = mats.finish.family;
    o.plate.userData.finishLabel = mats.finish.label;
    o.plate.userData.uvPeriod = mats.uvPeriod;
    o.edges.material = mats.edges;
    o.volume.material = mats.volume;
    o.basePlateOpacity = mats.basePlateOpacity;
    o.baseEdgeOpacity = mats.baseEdgeOpacity;
    o.baseVolOpacity = mats.baseVolOpacity;
    if (o.plate.geometry && o.plate.userData.size) {
      applyBoxWorldUV(
        o.plate.geometry,
        o.plate.userData.size.w,
        PLATE_H,
        o.plate.userData.size.d,
        mats.uvPeriod,
      );
    }
  });
}

function makeRoom(room) {
  const x1 = wx(room.x[0]),
    z1 = wz(room.x[1]);
  const x2 = wx(room.x[2]),
    z2 = wz(room.x[3]);
  const w = x2 - x1,
    d = z2 - z1;
  const cx = (x1 + x2) / 2,
    cz = (z1 + z2) / 2;
  const color = new THREE.Color(TYPE_META[room.type].color);
  const finish = floorFinishFor(room);

  const group = new THREE.Group();

  /* floor plate ? mode-aware finish from the session cache (PERF-05/VIS-02) */
  const mats = roomMaterials(room, color, finish);
  stylePlateEntry(mats, mode, PLATE_VARIANT);
  const plateGeo = new THREE.BoxGeometry(w, PLATE_H, d);
  applyBoxWorldUV(plateGeo, w, PLATE_H, d, mats.uvPeriod);
  const plate = new THREE.Mesh(plateGeo, mats.activePlate);
  plate.position.set(cx, SLAB_TOP + PLATE_H / 2, cz);
  plate.userData.roomId = room.id;
  plate.userData.keepMat = true;
  plate.userData.finishFamily = mats.finish.family;
  plate.userData.finishLabel = mats.finish.label;
  plate.userData.uvPeriod = mats.uvPeriod;
  plate.userData.size = { w: w, d: d };
  plate.receiveShadow = true;
  group.add(plate);

  /* crisp outline on the plate edge */
  const edges = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(w, PLATE_H, d)),
    mats.edges,
  );
  edges.userData.keepMat = true;
  edges.position.copy(plate.position);
  group.add(edges);

  /* translucent room volume ? the "glass" mass */
  const volume = new THREE.Mesh(
    new THREE.BoxGeometry(w, WALL_H, d),
    mats.volume,
  );
  volume.userData.roomId = room.id;
  volume.userData.keepMat = true;
  volume.position.set(cx, PLATE_H + WALL_H / 2, cz);
  group.add(volume);

  /* perimeter walls with doorways cut out */
  const worldRect = { x1: x1, z1: z1, x2: x2, z2: z2 };
  const parsedDoors = parseDoors(room.doors, worldRect);
  const fb = CURRENT_FLOOR_BATCH;
  let wallCols;
  if (!fb) {
    /* Variant A: unmodified accepted geometry path */
    wallCols = buildWalls(group, worldRect, parsedDoors, wallMat());
  } else if (fb.variant === "floor") {
    /* Variant B: collect every wall segment for one per-floor merge */
    const before = fb.wallFloorGeoms.length;
    wallCols = buildWalls(
      group,
      worldRect,
      parsedDoors,
      wallMat(),
      fb.wallFloorGeoms,
    );
    fb.wallSource += fb.wallFloorGeoms.length - before;
  } else {
    /* Variant C: merge this room's walls into one room-bounded mesh */
    const geoms = [];
    wallCols = buildWalls(group, worldRect, parsedDoors, wallMat(), geoms);
    fb.wallSource += geoms.length;
    if (geoms.length) {
      const meshes = addBatchedGeometry(group, geoms, wallMat(), {
        castShadow: true,
        receiveShadow: true,
        keepMat: true,
        name: "walls-room-" + room.id,
        recorder: BATCH,
        userData: {
          batchGroup: "walls",
          roomId: room.id,
          sourceCount: geoms.length,
        },
      });
      fb.wallMeshes += meshes.length;
      fb.wallZones += 1;
    }
  }

  /* cheer the place up: a coloured band along the walls plus art.
     Transparency note: accent bands stay unbatched in all variants to
     preserve transparent sort order/appearance (see buildWallAccents). */
  const accentHex = TYPE_META[room.type].color;
  const accentCount = buildWallAccents(
    group,
    worldRect,
    parsedDoors,
    accentHex,
  );
  if (fb) {
    fb.accentSource += accentCount;
    fb.accentMeshes += accentCount;
  }
  mountMurals(
    group,
    worldRect,
    parsedDoors,
    Math.abs(room.id.length * 7 + room.x[0]) % 3,
  );

  /* HTML label ? omitted for secondary compartments that share a name */
  const label = document.createElement("div");
  label.className = "room-label";
  label.textContent = room.name;
  labelsEl.appendChild(label);

  return {
    room: room,
    group: group,
    plate: plate,
    volume: volume,
    edges: edges,
    label: label,
    color: color,
    hideLabel: !!room.noLabel,
    center: new THREE.Vector3(cx, LABEL_Y, cz),
    rect: { x1: x1, z1: z1, x2: x2, z2: z2 },
    wallColliders: wallCols,
    basePlateOpacity: mats.basePlateOpacity,
    baseVolOpacity: mats.baseVolOpacity,
    baseEdgeOpacity: mats.baseEdgeOpacity,
  };
}

/* Wi-Fi APs and CCTV cameras, mounted high on walls — the building's
 * network and security kit made visible while walking through. One AP
 * (and one camera) per real room so they are seen everywhere, not just
 * in a couple of showpieces. */
function placeInfra(group, floor) {
  const ib = createBuilder({ collide: false });
  (floor.rooms || []).forEach(function (r) {
    /* stair cores hold no network kit */
    if (r.furn && r.furn.kind === "stair") return;

    const rect = {
      x1: wx(r.x[0]),
      z1: wz(r.x[1]),
      x2: wx(r.x[2]),
      z2: wz(r.x[3]),
    };
    const w = rect.x2 - rect.x1,
      d = rect.z2 - rect.z1;
    const area = w * d;
    if (area < 22) return; // skip cupboards
    const cx = (rect.x1 + rect.x2) / 2,
      cz = (rect.z1 + rect.z2) / 2;

    /* access point on the north wall (and a second on the south if large) */
    accessPoint(ib, cx, 2.38, rect.z1 + 0.22, 0); // face +z into room
    if (area > 90) accessPoint(ib, cx, 2.38, rect.z2 - 0.22, Math.PI);

    /* CCTV on the east wall, aimed west across the room (and west wall if large) */
    cctvCam(ib, rect.x2 - 0.05, 2.45, cz, Math.PI / 2); // east wall, aim west
    if (area > 90) cctvCam(ib, rect.x1 + 0.05, 2.45, cz, -Math.PI / 2);
  });

  group.add(ib.build());
}

function buildFloor(floor) {
  /* tear down previous */
  if (floorGroup) {
    scene.remove(floorGroup);
    floorGroup.traverse(function (o) {
      if (o.geometry) o.geometry.dispose();
      if (o.material) {
        // furniture reuses a shared material cache — never dispose those
        if (o.userData.keepMat) return;
        if (Array.isArray(o.material))
          o.material.forEach(function (m) {
            m.dispose();
          });
        else o.material.dispose();
      }
    });
  }
  labelsEl.innerHTML = "";
  roomObjs = {};
  pickMeshes = [];
  activeId = null;
  hoveredId = null;

  applyWallState(mode);
  floorGroup = new THREE.Group();

  /* PERF-10: per-floor batching context (null in Variant A). Temporary
     geometry arrays live only for this synchronous build and are cleared
     as soon as the merged meshes are created. */
  const floorBatch =
    BATCH_VARIANT === "off"
      ? null
      : {
          variant: BATCH_VARIANT,
          wallFloorGeoms: [],
          wallSource: 0,
          wallMeshes: 0,
          accentSource: 0,
          accentMeshes: 0,
          wallZones: 0,
          accentZones: 0,
          mergeMs0: BATCH.mergeMs,
        };
  CURRENT_FLOOR_BATCH = floorBatch;

  /* keep-out zones: stair cores, in world space — plus the approach in
     front of every core doorway, so furniture on the neighbouring side
     can never block a stair entrance */
  const coreList = floor.cores || [];
  const keep = coreList.map(function (c) {
    return {
      x1: wx(c.x[0]),
      z1: wz(c.x[1]),
      x2: wx(c.x[2]),
      z2: wz(c.x[3]),
    };
  });
  coreList.forEach(function (c) {
    const coreRect = {
      x1: wx(c.x[0]),
      z1: wz(c.x[1]),
      x2: wx(c.x[2]),
      z2: wz(c.x[3]),
    };
    keep.push.apply(keep, doorZones(c, coreRect));
  });

  /* everything a walker can bump into */
  const colliders = [];
  const roomRects = [];
  const stairTriggers = [];
  const stairSurfaces = [];
  const landingSpecs = [];

  /* furniture must never sit in a doorway — turn each opening into a
     small keep-out box before laying the room out */
  function doorZones(room, rect) {
    return (room.doors || []).map(function (d) {
      const side = d[0],
        at = d[1];
      const half = (d[2] || 3.2) / 2 + 0.6;
      const deep = 1.3;
      if (side === "n")
        return {
          x1: wx(at) - half,
          z1: rect.z1 - deep,
          x2: wx(at) + half,
          z2: rect.z1 + deep,
        };
      if (side === "s")
        return {
          x1: wx(at) - half,
          z1: rect.z2 - deep,
          x2: wx(at) + half,
          z2: rect.z2 + deep,
        };
      if (side === "w")
        return {
          x1: rect.x1 - deep,
          z1: wz(at) - half,
          x2: rect.x1 + deep,
          z2: wz(at) + half,
        };
      return {
        x1: rect.x2 - deep,
        z1: wz(at) - half,
        x2: rect.x2 + deep,
        z2: wz(at) + half,
      };
    });
  }

  floor.rooms.forEach(function (room) {
    const obj = makeRoom(room);
    floorGroup.add(obj.group);
    roomObjs[room.id] = obj;
    pickMeshes.push(obj.volume, obj.plate);
    colliders.push.apply(colliders, obj.wallColliders);
    roomRects.push({ id: room.id, rect: obj.rect });

    /* furniture inside the room, avoiding the stair cores and doors */
    const rect = {
      x1: wx(room.x[0]),
      z1: wz(room.x[1]),
      x2: wx(room.x[2]),
      z2: wz(room.x[3]),
    };
    /* furniture must never sit in a doorway or a stair-core approach;
       stair-core ROOMS build only the flight, which is walked *on* —
       same no-collide rule as the floor.cores path (FIX-02) */
    const fb = createBuilder(
      room.furn && room.furn.kind === "stair" ? { collide: false } : null,
    );
    furnishRoom(fb, room, rect, keep.concat(doorZones(room, rect)));
    floorGroup.add(fb.build());
    colliders.push.apply(colliders, fb.colliders());

    /* a room that *is* a stair core still needs a storey trigger */
    if (room.furn && room.furn.kind === "stair") {
      const L = stairLayout(rect);
      const trig = {
        id: room.id,
        coreKey: room.coreKey || room.id,
        up: L.top,
        down: L.bottom,
        mid: L.mid,
      };
      stairTriggers.push(trig);
      landingSpecs.push({
        trig: trig,
        rect: rect,
        doors: parseDoors(room.doors, rect),
      });
      stairSurfaces.push(L);
    }
  });

  /* stair cores: their own enclosure walls with a doorway, plus flight */
  (floor.cores || []).forEach(function (c) {
    const rect = {
      x1: wx(c.x[0]),
      z1: wz(c.x[1]),
      x2: wx(c.x[2]),
      z2: wz(c.x[3]),
    };
    const coreGroup = new THREE.Group();
    const coreDoors = parseDoors(c.doors, rect);
    if (!floorBatch) {
      colliders.push.apply(
        colliders,
        buildWalls(coreGroup, rect, coreDoors, wallMat()),
      );
    } else if (floorBatch.variant === "floor") {
      const before = floorBatch.wallFloorGeoms.length;
      colliders.push.apply(
        colliders,
        buildWalls(
          coreGroup,
          rect,
          coreDoors,
          wallMat(),
          floorBatch.wallFloorGeoms,
        ),
      );
      floorBatch.wallSource += floorBatch.wallFloorGeoms.length - before;
    } else {
      const geoms = [];
      colliders.push.apply(
        colliders,
        buildWalls(coreGroup, rect, coreDoors, wallMat(), geoms),
      );
      floorBatch.wallSource += geoms.length;
      if (geoms.length) {
        const meshes = addBatchedGeometry(coreGroup, geoms, wallMat(), {
          castShadow: true,
          receiveShadow: true,
          keepMat: true,
          name: "walls-core-" + c.id,
          recorder: BATCH,
          userData: {
            batchGroup: "walls",
            coreId: c.id,
            sourceCount: geoms.length,
          },
        });
        floorBatch.wallMeshes += meshes.length;
        floorBatch.wallZones += 1;
      }
    }

    /* the flight is walked *on*, not into — so it registers no colliders */
    const sb = createBuilder({ collide: false });
    buildStair(sb, rect);
    coreGroup.add(sb.build());
    floorGroup.add(coreGroup);

    /* the two points of the flight where a walker changes storey */
    const L = stairLayout(rect);
    const trig = {
      id: c.id,
      coreKey: c.coreKey || c.id,
      up: L.top,
      down: L.bottom,
      mid: L.mid,
    };
    stairTriggers.push(trig);
    landingSpecs.push({
      trig: trig,
      rect: rect,
      doors: parseDoors(c.doors, rect),
    });
    stairSurfaces.push(L);
  });

  /* PERF-10 Variant B: add the per-floor merged wall mesh, then release
     the temporary geometry array. (Accent bands stay unbatched — see
     buildWallAccents for the transparent-sorting trade-off.) */
  if (floorBatch && floorBatch.variant === "floor") {
    if (floorBatch.wallFloorGeoms.length) {
      const meshes = addBatchedGeometry(
        floorGroup,
        floorBatch.wallFloorGeoms,
        wallMat(),
        {
          castShadow: true,
          receiveShadow: true,
          keepMat: true,
          name: "walls-floor-" + floor.id,
          recorder: BATCH,
          userData: {
            batchGroup: "walls",
            floorId: floor.id,
            sourceCount: floorBatch.wallFloorGeoms.length,
          },
        },
      );
      floorBatch.wallMeshes += meshes.length;
      floorBatch.wallZones += 1;
    }
    floorBatch.wallFloorGeoms = [];
  }

  if (floorBatch) {
    const fstat = {
      floorId: floor.id,
      wallSource: floorBatch.wallSource,
      wallMeshes: floorBatch.wallMeshes,
      accentSource: floorBatch.accentSource,
      accentMeshes: floorBatch.accentMeshes,
      accentBatched: false,
      accentBatchingReason: "transparent-sorting-parity",
      sourceStaticMeshes: floorBatch.wallSource + floorBatch.accentSource,
      batchedStaticMeshes: floorBatch.wallMeshes + floorBatch.accentMeshes,
      wallZones: floorBatch.wallZones,
      accentZones: floorBatch.accentZones,
      mergeMs: +(BATCH.mergeMs - floorBatch.mergeMs0).toFixed(3),
    };
    BATCH.floor = fstat;
    BATCH.floors[floor.id] = fstat;
    CURRENT_FLOOR_BATCH = null;
  }

  /* Wi-Fi APs + CCTV cameras around the floor */
  placeInfra(floorGroup, floor);

  /* VIS-02C: apply the active mode's finish to every cached room material
     (including other storeys) and the freshly built current-floor meshes */
  applyPlateState(mode);

  scene.add(floorGroup);

  /* new scene contents: refresh the frozen shadow map once (PERF-03) and
     make sure the next frame is drawn (PERF-04) */
  invalidateShadows();
  requestRender();

  if (walk) {
    walk.setColliders(colliders);
    walk.roomRects = roomRects;
    walk.stairTriggers = stairTriggers;
    walk.stairSurfaces = stairSurfaces;
    /* translucent volumes are an orbit-view aid only */
    if (mode === "walk") {
      Object.keys(roomObjs).forEach(function (k) {
        roomObjs[k].volume.visible = false;
      });
    }
    /* safe landing spot per stair core, computed against the colliders of
       THIS floor: just outside the core's doorway, flat plate ground,
       collision-free, clear of every trigger zone, facing the room the
       door opens into (Session 03d) */
    landingSpecs.forEach(function (spec) {
      spec.trig.land = findLanding(spec.rect, spec.doors);
    });
  }

  badgeEl.textContent = floor.label + " · 3D";
  resetPanel();
}

/** Landing spot for a stair core (Session 03d): candidates step out of
 *  each doorway into the neighbouring room; the first one that is flat,
 *  collision-free and outside every trigger zone wins. Returns
 *  { x, z, yaw } facing away from the core, or null. */
function findLanding(rect, doors) {
  if (!doors || !walk) return null;
  const B = walk.bounds;
  const cands = [];
  ["n", "s", "w", "e"].forEach(function (side) {
    (doors[side] || []).forEach(function (d) {
      const frac = d[0];
      if (side === "n" || side === "s") {
        const dx = rect.x1 + (rect.x2 - rect.x1) * frac;
        const out = side === "n" ? -1 : 1;
        [1.4, 1.9, 2.5].forEach(function (dist) {
          cands.push({
            x: dx,
            z: (side === "n" ? rect.z1 : rect.z2) + out * dist,
            dx: 0,
            dz: out,
          });
          cands.push({
            x: dx - 0.8,
            z: (side === "n" ? rect.z1 : rect.z2) + out * dist,
            dx: 0,
            dz: out,
          });
          cands.push({
            x: dx + 0.8,
            z: (side === "n" ? rect.z1 : rect.z2) + out * dist,
            dx: 0,
            dz: out,
          });
        });
      } else {
        const dz2 = rect.z1 + (rect.z2 - rect.z1) * frac;
        const out = side === "w" ? -1 : 1;
        [1.4, 1.9, 2.5].forEach(function (dist) {
          cands.push({
            x: (side === "w" ? rect.x1 : rect.x2) + out * dist,
            z: dz2,
            dx: out,
            dz: 0,
          });
          cands.push({
            x: (side === "w" ? rect.x1 : rect.x2) + out * dist,
            z: dz2 - 0.8,
            dx: out,
            dz: 0,
          });
          cands.push({
            x: (side === "w" ? rect.x1 : rect.x2) + out * dist,
            z: dz2 + 0.8,
            dx: out,
            dz: 0,
          });
        });
      }
    });
  });
  for (let i = 0; i < cands.length; i++) {
    const c = cands[i];
    if (
      c.x < B.minX + 1 ||
      c.x > B.maxX - 1 ||
      c.z < B.minZ + 1 ||
      c.z > B.maxZ - 1
    )
      continue;
    /* flat, at plate level — never on another flight */
    if (Math.abs(walk.floorAt(c.x, c.z) - PLATE_H) > 0.01) continue;
    /* collision-free: the resolver must return the same point */
    const s = walk._resolve(c.x, c.z);
    if (Math.abs(s[0] - c.x) > 0.02 || Math.abs(s[1] - c.z) > 0.02) continue;
    /* outside every trigger zone (with margin) so no prompt fires on
       arrival — re-entry must be deliberate */
    let clear = true;
    for (let t = 0; t < walk.stairTriggers.length; t++) {
      const tr = walk.stairTriggers[t];
      if (Math.hypot(c.x - tr.up.x, c.z - tr.up.z) < 2.2) clear = false;
      if (Math.hypot(c.x - tr.down.x, c.z - tr.down.z) < 2.2) clear = false;
    }
    if (!clear) continue;
    /* face the room the doorway opens into */
    const yaw = Math.atan2(-c.dx, -c.dz);
    return { x: c.x, z: c.z, yaw: yaw };
  }
  return null;
}

/* ---------- highlight ---------- */

function applyHighlight() {
  const walkMode = mode === "walk";
  Object.keys(roomObjs).forEach(function (id) {
    const o = roomObjs[id];
    const isActive = id === activeId;
    const isHover = id === hoveredId && !isActive;

    o.plate.material.opacity = isActive ? 1 : isHover ? 1 : o.basePlateOpacity;
    /* Walk mode: automatic room selection still updates Room Details, but
       must not add any floor emissive glow/brightness change. Orbit keeps
       the accepted hover/active emissive highlight. */
    o.plate.material.emissiveIntensity = walkMode
      ? 0
      : isActive
        ? 0.55
        : isHover
          ? 0.3
          : 0;
    o.volume.material.opacity = isActive
      ? 0.42
      : isHover
        ? 0.26
        : o.baseVolOpacity;
    o.edges.material.opacity = isActive ? 1 : isHover ? 1 : o.baseEdgeOpacity;

    o.label.classList.toggle("active", isActive);
    o.label.classList.toggle("hover", isHover);
  });
  requestRender(); // material state changed — draw it (PERF-04)
}

/* ---------- picking ---------- */

function pickAt(clientX, clientY) {
  const rect = stage.getBoundingClientRect();
  mouse.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  mouse.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(mouse, camera);
  const hits = raycaster.intersectObjects(pickMeshes, false);
  return hits.length ? hits[0].object.userData.roomId : null;
}

/* ---------- pointer handling ---------- */

let downX = 0,
  downY = 0,
  downT = 0,
  dragging = false;

stage.addEventListener("pointerdown", function (e) {
  downX = e.clientX;
  downY = e.clientY;
  downT = Date.now();
  dragging = false;
  stage.classList.add("dragging");
});

stage.addEventListener("pointermove", function (e) {
  if (mode === "walk") return;
  if (e.buttons) {
    if (Math.abs(e.clientX - downX) > 5 || Math.abs(e.clientY - downY) > 5)
      dragging = true;
    return;
  }
  if (!webglOk || !camera) return; // raycaster/camera exist only after initGL()
  const id = pickAt(e.clientX, e.clientY);
  if (id !== hoveredId) {
    hoveredId = id;
    stage.classList.toggle("pointer", !!id);
    applyHighlight();
  }
});

stage.addEventListener("pointerup", function (e) {
  stage.classList.remove("dragging");
  if (mode === "walk") return;
  // no raycaster until initGL() — neither without WebGL (AUD-02) nor
  // during the async first-paint window (PERF-06)
  if (!webglOk || !camera) return;
  if (dragging || Date.now() - downT > 600) return;
  const id = pickAt(e.clientX, e.clientY);
  if (id) selectRoom(id);
});

stage.addEventListener("pointerleave", function () {
  stage.classList.remove("dragging", "pointer");
  if (hoveredId) {
    hoveredId = null;
    applyHighlight();
  }
});

/* ---------- render loop ---------- */

/* PERF-04: render only when something actually changed. OrbitControls
   raises "change" for user input, and its update() returns true while
   damping or autoRotate are still moving the camera — those frames keep
   rendering; a settled, idle orbit renders nothing. */
let needsRender = true;
function requestRender() {
  needsRender = true;
}

/* PERF-03: the shadow map is frozen (autoUpdate off) — re-render it once
   after anything that changes the scene's casters or receivers. */
function invalidateShadows() {
  if (webglOk) renderer.shadowMap.needsUpdate = true;
}

/* PERF-06: the loading note is removed after the first drawn frame */
let firstFrameDone = false;
function showLoading() {
  const el = document.createElement("div");
  el.className = "stage-loading";
  el.id = "stageLoading";
  el.textContent = "Building 3D view\u2026";
  stageCanvas.appendChild(el);
}
function hideLoading() {
  const el = document.getElementById("stageLoading");
  if (el && el.parentNode) el.parentNode.removeChild(el);
}

const projV = new THREE.Vector3();

function updateLabels() {
  const rect = stage.getBoundingClientRect();
  Object.keys(roomObjs).forEach(function (id) {
    const o = roomObjs[id];
    if (o.hideLabel) {
      o.label.style.display = "none";
      return;
    }
    projV.copy(o.center).project(camera);
    if (projV.z > 1) {
      o.label.style.display = "none";
      return;
    }
    const x = (projV.x * 0.5 + 0.5) * rect.width;
    const y = (-projV.y * 0.5 + 0.5) * rect.height;
    if (x < -80 || x > rect.width + 80 || y < -30 || y > rect.height + 30) {
      o.label.style.display = "none";
      return;
    }
    o.label.style.display = "";
    o.label.style.left = x + "px";
    o.label.style.top = y + "px";
  });
}

let lastT = performance.now();
let walkRoomId = null;
let storeyLock = 0; // blocks instant bounce after a transition

/* which room is the walker standing in? */
function updateWalkRoom() {
  if (!walk || !walk.roomRects) return;
  const x = camera.position.x,
    z = camera.position.z;
  let found = null;
  for (let i = 0; i < walk.roomRects.length; i++) {
    const r = walk.roomRects[i].rect;
    if (x >= r.x1 && x <= r.x2 && z >= r.z1 && z <= r.z2) {
      found = walk.roomRects[i].id;
      break;
    }
  }
  if (found && found !== walkRoomId) {
    walkRoomId = found;
    selectRoom(found, { noOpen: true });
  }
}

/** move one storey up (+1) or down (-1) using the stairs */
function changeStorey(delta) {
  const i = FLOORS.findIndex(function (f) {
    return f.id === currentFloor.id;
  });
  const n = i + delta;
  if (n < 0 || n >= FLOORS.length) return false;

  /* remember which stair core we used, so we land on the same one */
  const used = promptCore ? promptCore.coreKey || promptCore.id : null;
  selectFloor(FLOORS[n].id);

  const trig = (walk.stairTriggers || []).find(function (t) {
    return (t.coreKey || t.id) === used;
  });
  if (trig && trig.land) {
    /* safe landing (Session 03d): flat ground just outside the core's
       doorway, clear of every trigger zone, facing the neighbouring room.
       promptKey stays null: no prompt can fire at the landing — the walker
       has to walk back into a trigger zone on purpose to be asked again */
    walk.spawn(trig.land.x, trig.land.z, trig.land.yaw, 0);
    promptKey = null;
  } else {
    /* fallback (no landing spot found): land at the head/foot of the
       flight and stay quiet about that zone so the prompt does not
       immediately reappear */
    const target = trig ? (delta > 0 ? trig.up : trig.down) : null;
    walk.spawn(
      target ? target.x : camera.position.x,
      target ? target.z : camera.position.z,
      walk.yaw,
      walk.pitch,
    );
    promptKey = used ? used + (delta > 0 ? ":up" : ":down") : null;
  }
  /* drop any movement input held through the transition */
  walk.keys.clear();

  promptCore = null;
  storeyLock = 1.1;
  return true;
}

/* walking onto the head of a flight goes up, onto its foot goes down */
/* Walking onto a flight asks before changing storey — nothing moves
   unless the walker says yes. */
function checkStairTriggers() {
  if (!walk || !walk.stairTriggers || !walk.stairTriggers.length) {
    hideStairPrompt();
    return;
  }
  const x = camera.position.x,
    z = camera.position.z;
  const R = 1.6;
  let hit = null,
    dir = 0;

  for (let i = 0; i < walk.stairTriggers.length; i++) {
    const t = walk.stairTriggers[i];
    if (Math.hypot(x - t.up.x, z - t.up.z) < R) {
      hit = t;
      dir = 1;
      break;
    }
    if (Math.hypot(x - t.down.x, z - t.down.z) < R) {
      hit = t;
      dir = -1;
      break;
    }
  }

  /* only reopen when the walker enters a *different* zone — otherwise
     No would just get re-asked on the very next frame */
  const key = hit
    ? (hit.coreKey || hit.id) + (dir > 0 ? ":up" : ":down")
    : null;
  if (key === promptKey) return;
  promptKey = key;

  if (!hit) {
    hideStairPrompt();
    return;
  }
  showStairPrompt(hit);
}

/* ---------- stair prompt ---------- */

const stairPromptEl = document.getElementById("stairPrompt");
const stairTitleEl = document.getElementById("stairTitle");
const stairQuestionEl = document.getElementById("stairQuestion");
let promptCore = null;
let promptKey = null;
let promptPrevFocus = null; // where focus was before the dialog opened
stairPromptEl.inert = true; // hidden dialog stays out of the tab order (AUD-05)

function floorLabel(delta) {
  const i = FLOORS.findIndex(function (f) {
    return f.id === currentFloor.id;
  });
  const n = i + delta;
  return n >= 0 && n < FLOORS.length ? FLOORS[n].label : null;
}

function showStairPrompt(core) {
  promptCore = core;
  const up = floorLabel(1),
    down = floorLabel(-1);

  /* Session 03d design: current floor in the title; a blue primary "go
     up", a neutral "go down" and a neutral cancel; only valid
     destinations are shown. */
  stairTitleEl.textContent = "Stairs — " + currentFloor.label;
  stairQuestionEl.textContent = "Change storey?";

  const upBtn = stairPromptEl.querySelector("#stairUp");
  const downBtn = stairPromptEl.querySelector("#stairDown");
  if (up) {
    upBtn.style.display = "";
    upBtn.textContent = "↑ Go up to " + up;
  } else upBtn.style.display = "none";
  if (down) {
    downBtn.style.display = "";
    downBtn.textContent = "↓ Go down to " + down;
  } else downBtn.style.display = "none";

  stairPromptEl.classList.add("show");
  stairPromptEl.inert = false;
  /* give the dialog a focus point: the first answerable button, so the
     keyboard lands on the primary action (AUD-05) */
  promptPrevFocus = document.activeElement;
  const focusBtn = Array.prototype.find.call(
    stairPromptEl.querySelectorAll(".stair-btn"),
    function (b) {
      return !b.disabled && b.style.display !== "none";
    },
  );
  if (focusBtn) focusBtn.focus();
  if (walk) walk.frozen = true; // the dialog owns the arrow keys
}

function hideStairPrompt() {
  promptCore = null;
  if (stairPromptEl) {
    stairPromptEl.classList.remove("show");
    stairPromptEl.inert = true;
    /* hand focus back to where it was before the dialog opened */
    if (promptPrevFocus && document.contains(promptPrevFocus)) {
      promptPrevFocus.focus();
    } else if (
      document.activeElement &&
      stairPromptEl.contains(document.activeElement)
    ) {
      document.activeElement.blur();
    }
    promptPrevFocus = null;
  }
  if (walk) walk.frozen = false;
}

/* while the dialog is up the arrows answer it instead of walking */
window.addEventListener("keydown", function (e) {
  if (!stairPromptEl || !stairPromptEl.classList.contains("show")) return;
  if (e.key === "Tab") {
    /* keep Tab inside the open dialog (AUD-05) */
    const btns = Array.prototype.filter.call(
      stairPromptEl.querySelectorAll(".stair-btn"),
      function (b) {
        return !b.disabled && b.style.display !== "none";
      },
    );
    if (btns.length) {
      const first = btns[0],
        last = btns[btns.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
    return;
  }
  /* the arrows pick a DIRECTION, not a button — up always goes up */
  if (e.key === "ArrowUp") {
    e.preventDefault();
    if (floorLabel(1) && changeStorey(1)) hideStairPrompt();
  } else if (e.key === "ArrowDown") {
    e.preventDefault();
    if (floorLabel(-1) && changeStorey(-1)) hideStairPrompt();
  } else if (e.key === "Enter" || e.key === "ArrowRight") {
    e.preventDefault();
    /* Enter activates the primary action: up when available, else down */
    const upBtn = document.getElementById("stairUp");
    if (upBtn.style.display !== "none") upBtn.click();
    else document.getElementById("stairDown").click();
  } else if (e.key === "Escape" || e.key === "ArrowLeft") {
    e.preventDefault();
    if (e.key === "Escape") {
      /* Escape must close ONLY the prompt, not walk mode. This handler is
       * registered before the walk-exit handler (window keydowns fire in
       * registration order), and by the time that handler runs the prompt
       * is already dismissed here — a "show"-class guard over there would
       * see nothing. Stopping propagation is the reliable guard (AUD-01). */
      e.stopImmediatePropagation();
    }
    document.getElementById("stairStay").click();
  }
});

document.getElementById("stairUp").addEventListener("click", function () {
  if (changeStorey(1)) hideStairPrompt();
});
document.getElementById("stairDown").addEventListener("click", function () {
  if (changeStorey(-1)) hideStairPrompt();
});
document.getElementById("stairStay").addEventListener("click", hideStairPrompt);

function animate() {
  requestAnimationFrame(animate);
  if (!webglOk || document.hidden) return;

  const now = performance.now();
  const dt = Math.min((now - lastT) / 1000, 0.1);
  lastT = now;

  if (mode === "walk") {
    walk.update(dt);
    if (walkLight)
      walkLight.position.set(camera.position.x, TOP - 0.35, camera.position.z);
    if (storeyLock > 0) storeyLock -= dt;
    updateWalkRoom();
    checkStairTriggers();

    /* sprint opens the field of view, like a game */
    const wantFov = 70 + walk.fovBoost * 7;
    if (Math.abs(camera.fov - wantFov) > 0.02) {
      camera.fov = wantFov;
      camera.updateProjectionMatrix();
    }
    /* walking is continuous: the camera moves every frame */
    renderer.render(scene, camera);
  } else {
    /* damping and autoRotate report whether they are still moving */
    if (controls.update()) needsRender = true;
    if (needsRender) {
      updateLabels();
      renderer.render(scene, camera);
      needsRender = false;
    }
  }

  if (!firstFrameDone) {
    firstFrameDone = true;
    hideLoading();
  }
}

function onResize() {
  /* camera/renderer do not exist until initGL() — the async first-paint
     yield (PERF-06) means a resize callback can arrive before them */
  if (!webglOk || !camera) return;
  const w = stage.clientWidth,
    h = stage.clientHeight;
  if (!w || !h) return;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h);
  requestRender(); // the canvas is stale after a resize (PERF-04)
}

/* ---------- UI: tabs, stats, legend ---------- */

function renderTabs() {
  floorTabsEl.innerHTML = "";
  FLOORS.forEach(function (f, i) {
    const b = document.createElement("button");
    b.className = "floor-tab";
    b.setAttribute("role", "tab");
    b.setAttribute(
      "aria-selected",
      f.id === currentFloor.id ? "true" : "false",
    );
    b.dataset.floor = f.id;
    b.innerHTML = '<span class="num">' + f.short + "</span>" + f.label;
    b.addEventListener("click", function () {
      selectFloor(f.id);
    });
    b.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        const n =
          (i + (e.key === "ArrowRight" ? 1 : FLOORS.length - 1)) %
          FLOORS.length;
        selectFloor(FLOORS[n].id);
        floorTabsEl.children[n].focus();
      }
    });
    floorTabsEl.appendChild(b);
  });
}

function renderStats() {
  const s = currentFloor.stats;
  const items = [
    { k: "Wired drops", v: s.drops, cls: "accent" },
    { k: "Wi-Fi 6E APs", v: s.ap, cls: "" },
    { k: "IP CCTV", v: s.cctv, cls: "" },
    { k: "Lab / staff PCs", v: s.pcs, cls: "gold" },
    { k: "Distribution", v: s.closet, cls: "accent" },
    { k: "Floor area", v: s.area, cls: "" },
  ];
  statsBarEl.innerHTML = items
    .map(function (it) {
      return (
        '<div class="stat ' +
        it.cls +
        '"><div class="k">' +
        it.k +
        '</div><div class="v">' +
        it.v +
        "</div></div>"
      );
    })
    .join("");
}

function renderLegend() {
  legendEl.innerHTML = Object.keys(TYPE_META)
    .map(function (k) {
      const m = TYPE_META[k];
      return (
        '<span class="legend-item"><span class="legend-swatch" style="background:' +
        m.color +
        "33;border-color:" +
        m.color +
        '"></span>' +
        m.label +
        "</span>"
      );
    })
    .join("");
}

function selectFloor(id) {
  const f = FLOORS.find(function (x) {
    return x.id === id;
  });
  if (!f || f === currentFloor) return;
  currentFloor = f;
  Array.prototype.forEach.call(floorTabsEl.children, function (b) {
    b.setAttribute("aria-selected", b.dataset.floor === id ? "true" : "false");
  });
  renderStats();
  if (!webglOk || !camera) return;
  buildFloor(f);

  /* still walking: drop the walker into the new storey */
  if (mode === "walk") {
    walkRoomId = null;
    hideStairPrompt();
    const p = pickSpawn();
    walk.spawn(p.x, p.z, walk.yaw, walk.pitch);
  }
}

/* ---------- room side panel ---------- */

function selectRoom(id, opts) {
  let room = currentFloor.rooms.find(function (r) {
    return r.id === id;
  });
  if (!room) return;
  /* secondary compartments report as their parent room */
  if (room.alias) {
    const parent = currentFloor.rooms.find(function (r) {
      return r.id === room.alias;
    });
    if (parent) room = parent;
  }
  activeId = id;
  applyHighlight();

  const meta = TYPE_META[room.type];
  const metric = function (k, v) {
    const na = v === 0 || v == null;
    return (
      '<div class="metric"><div class="k">' +
      k +
      '</div><div class="v' +
      (na ? " na" : "") +
      '">' +
      (na ? "—" : v) +
      "</div></div>"
    );
  };

  panelBody.innerHTML =
    '<span class="room-type" style="color:' +
    meta.color +
    ";border-color:" +
    meta.color +
    '66">' +
    '<span class="dot" style="background:' +
    meta.color +
    '"></span>' +
    meta.label +
    "</span>" +
    '<h3 class="room-name">' +
    room.name +
    "</h3>" +
    '<div class="room-floor">' +
    currentFloor.label +
    " · Blok Mawar</div>" +
    '<p class="room-desc">' +
    room.desc +
    "</p>" +
    '<div class="metric-grid">' +
    metric("Workstations", room.pcs) +
    metric("Wired drops", room.drops) +
    metric("Wi-Fi APs", room.ap) +
    metric("IP CCTV", room.cctv) +
    "</div>" +
    '<div class="spec-list">' +
    '<div class="spec"><span class="k">VLAN</span><span class="v mono gold">' +
    room.vlan +
    "</span></div>" +
    '<div class="spec"><span class="k">Segment</span><span class="v">' +
    room.vlanName +
    "</span></div>" +
    '<div class="spec"><span class="k">Closet</span><span class="v mono">' +
    room.closet +
    "</span></div>" +
    '<div class="spec"><span class="k">Uplink</span><span class="v">10G/25G OM4 riser → MDF</span></div>' +
    "</div>";

  if (!(opts && opts.noOpen)) sidePanel.classList.add("open");
}

function resetPanel() {
  panelBody.innerHTML =
    '<div class="panel-empty"><span class="big">Click any room in the 3D model</span>' +
    "Drag to orbit around the floor, then click a room to see its capacity, cabling, VLAN and " +
    "distribution closet.</div>";
  sidePanel.classList.remove("open");
}

document.getElementById("panelClose").addEventListener("click", function () {
  sidePanel.classList.remove("open");
  activeId = null;
  applyHighlight();
});

/* ---------- walkthrough mode ---------- */

const walkBtn = document.getElementById("walkBtn");
const hintEl = document.getElementById("toolbarHint");

/** a free-standing point inside the biggest room, facing across it
 *  so the furniture is in view rather than a blank wall */
function pickSpawn() {
  const rects = (walk && walk.roomRects) || [];
  let best = null,
    bestArea = 0;
  rects.forEach(function (rr) {
    const r = rr.rect;
    const a = (r.x2 - r.x1) * (r.z2 - r.z1);
    if (a > bestArea) {
      bestArea = a;
      best = r;
    }
  });
  if (!best) return { x: 0, z: 0 };

  const cx = (best.x1 + best.x2) / 2;
  const cz = (best.z1 + best.z2) / 2;
  const d = Math.min(best.z2 - best.z1, best.x2 - best.x1);

  /* preference order: just south of centre (looking north across the
     room), then the centre, then a ring around it */
  const cands = [
    [cx, cz + d * 0.22],
    [cx, cz],
  ];
  for (let i = -1; i <= 1; i++) {
    for (let j = -1; j <= 1; j++) {
      if (i === 0 && j === 0) continue;
      cands.push([cx + i * 3.2, cz + j * 3.2]);
    }
  }

  for (let n = 0; n < cands.length; n++) {
    const px = cands[n][0],
      pz = cands[n][1];
    const s = walk._resolve(px, pz);
    if (Math.abs(s[0] - px) < 0.02 && Math.abs(s[1] - pz) < 0.02)
      return { x: px, z: pz };
  }
  return { x: cx, z: cz };
}

function setMode(next) {
  if (mode === next || !webglOk || !camera) return;
  const walking = next === "walk";
  mode = next;

  /* VIS-02C: swap wall/plate finishes via uniform + texture binds only
     (pre-warmed material variants, no needsUpdate, no transparent toggle) */
  applyWallState(mode);
  applyPlateState(mode);

  controls.enabled = !walking;

  /* first person needs a wider view than the model orbit — and a nearer
     clip plane: the walker keeps 0.33 m from walls and furniture, and
     the orbit near plane (0.5 m) would slice through them up close */
  camera.fov = walking ? 70 : 42;
  camera.near = walking ? 0.12 : 0.5;
  camera.updateProjectionMatrix();

  if (walking) {
    controls.autoRotate = false;
    autoBtn.classList.remove("on");
    if (ceilingMesh) ceilingMesh.visible = true;
    if (skyTexture) scene.background = skyTexture;
    if (outdoorGroup) outdoorGroup.visible = true;
    if (walkLight) walkLight.intensity = walkLightIntensity();

    /* the translucent room volumes are an orbit-view aid — from inside
       they just wash the whole view with tint */
    Object.keys(roomObjs).forEach(function (k) {
      roomObjs[k].volume.visible = false;
    });

    const p = pickSpawn();
    walk.spawn(p.x, p.z, 0, -0.16);
    walk.setEnabled(true);
    labelsEl.style.display = "none";
    storeyLock = 1.0;
  } else {
    if (ceilingMesh) ceilingMesh.visible = false;
    scene.background = null;
    if (outdoorGroup) outdoorGroup.visible = false;
    if (walkLight) walkLight.intensity = 0;
    walk.setEnabled(false);
    labelsEl.style.display = "";
    walkRoomId = null;
    hideStairPrompt();

    Object.keys(roomObjs).forEach(function (k) {
      roomObjs[k].volume.visible = true;
    });

    camera.rotation.set(0, 0, 0);
    camera.position.set(44, 62, 52);
    controls.target.set(0, 1.4, 0);
    controls.enabled = true;
    controls.update();
  }

  /* keep hover/selected highlight semantics across the mode flip */
  applyHighlight();

  /* scene contents changed (ceiling/sky/volumes) — refresh the frozen
     shadow map once and draw the new state (PERF-03/04) */
  invalidateShadows();
  requestRender();

  stage.classList.toggle("walking", walking);
  document.body.classList.toggle("walking", walking);
  walkBtn.textContent = walking ? "Exit walkthrough" : "Walk inside";
  walkBtn.classList.toggle("on", walking);
  hintEl.innerHTML = walking
    ? "<b>WASD</b> / arrows walk · <b>Shift</b> run · <b>mouse</b> look · <b>Esc</b> release cursor"
    : "<b>Drag</b> rotate · <b>scroll</b> zoom · <b>right-drag</b> pan · <b>click a room</b> for details";
}

walkBtn.addEventListener("click", function () {
  setMode(mode === "walk" ? "orbit" : "walk");
});

/* Esc leaves the walkthrough even when the browser already
   released the pointer lock on its own */
window.addEventListener("keydown", function (e) {
  if (e.key === "Escape" && mode === "walk") setMode("orbit");
});

/* ---------- toolbar ---------- */

document.getElementById("zoomIn").addEventListener("click", function () {
  if (!webglOk || !camera) return;
  camera.position.lerp(controls.target, 0.16);
  requestRender();
});
document.getElementById("zoomOut").addEventListener("click", function () {
  if (!webglOk || !camera) return;
  camera.position
    .sub(controls.target)
    .multiplyScalar(1.18)
    .add(controls.target);
  requestRender();
});
document.getElementById("zoomReset").addEventListener("click", function () {
  if (!webglOk || !camera) return;
  camera.position.set(44, 62, 52);
  controls.target.set(0, 1.4, 0);
  controls.update();
  requestRender();
});
const autoBtn = document.getElementById("autoRotate");
autoBtn.addEventListener("click", function () {
  if (!webglOk || !camera) return;
  controls.autoRotate = !controls.autoRotate;
  autoBtn.classList.toggle("on", controls.autoRotate);
  requestRender();
});

/* ---------- init ---------- */

/* VIS-01 warm-up: prepare every shader program (both viewing modes — incl.
   the ceiling, outdoor ground and sky equirect background) under the
   loading state, so no shader compiles happen on the first walk entry or
   on later mode/floor switches. The canvas is still covered by the
   loading overlay; the orbit presentation is restored before animate(). */
function warmUpRenderer() {
  if (!webglOk || !renderer || !scene || !camera) return;

  /* VIS-02: prepare every material variant at init under the loading
     state — the opaque floor-plate variant (Walk / Orbit B), the wall
     map program and all four screen/board emissive-map materials. These
     variants exist as real material instances (no runtime transparent
     toggle, no needsUpdate), so compiling them here keeps the shader
     program count flat for the whole session. */
  const warmGroup = new THREE.Group();
  const warmGeo = new THREE.BoxGeometry(0.06, 0.06, 0.06);
  const warmMats = [];
  const firstRoomKey = Object.keys(ROOM_MATS)[0];
  if (firstRoomKey) {
    /* compile both plate rendering paths (transparent Variant A and
       opaque Walk / Variant B) regardless of the active diagnostic */
    warmMats.push(ROOM_MATS[firstRoomKey].plateA);
    warmMats.push(ROOM_MATS[firstRoomKey].plateOpaque);
  }
  warmUpSurfaceMaterials().forEach(function (m) {
    if (m) warmMats.push(m);
  });
  warmMats.forEach(function (mat, i) {
    const mesh = new THREE.Mesh(warmGeo, mat);
    mesh.position.set(-24 + i * 0.25, 4.0, 0);
    warmGroup.add(mesh);
  });
  scene.add(warmGroup);

  renderer.compile(scene, camera);
  const bg = scene.background;
  const ceilVis = ceilingMesh ? ceilingMesh.visible : false;
  const outVis = outdoorGroup ? outdoorGroup.visible : false;
  const wl = walkLight ? walkLight.intensity : 0;
  if (ceilingMesh) ceilingMesh.visible = true;
  if (outdoorGroup) outdoorGroup.visible = true;
  if (skyTexture) scene.background = skyTexture;
  if (walkLight) walkLight.intensity = walkLightIntensity();
  renderer.render(scene, camera);
  if (ceilingMesh) ceilingMesh.visible = ceilVis;
  if (outdoorGroup) outdoorGroup.visible = outVis;
  scene.background = bg;
  if (walkLight) walkLight.intensity = wl;
  renderer.render(scene, camera);

  scene.remove(warmGroup);
  warmGeo.dispose();
}

/* VIS-02 diagnostics (read-only snapshot for tests/evidence) */
function surfaceInfoSnapshot() {
  const plates = [];
  Object.keys(ROOM_MATS).forEach(function (k) {
    const m = ROOM_MATS[k];
    const active = m.activePlate;
    plates.push({
      key: k,
      roomId: m.roomId,
      family: m.finish.family,
      familyLabel: m.finish.label,
      period: m.finish.period,
      tile: m.finish.tile,
      finishTextureUuid: m.finish.texture.uuid,
      uvPeriod: m.uvPeriod,
      opacity: m.basePlateOpacity,
      activeSurfaceKey: active.userData.surfaceKey,
      activeTransparent: active.transparent,
      activeMapUuid: active.map ? active.map.uuid : null,
      activeColor: active.color.getHexString(),
      activeRoughness: +active.roughness.toFixed(3),
      activeMetalness: +active.metalness.toFixed(3),
      activeEnv: active.envMapIntensity,
      edgesColor: m.edges.color.getHexString(),
      edgesOpacity: m.edges.opacity,
    });
  });
  const ceilMat =
    ceilingMesh && ceilingMesh.children[0]
      ? ceilingMesh.children[0].material
      : null;
  return {
    mode: mode,
    plateVariant: PLATE_VARIANT,
    srgb: isSrgbEnabled(),
    texGenMs: TEXTURE_INIT_MS,
    texTotalMs: textureTotalMs(),
    texStats: textureStats(),
    wall: WALL_MAT
      ? {
          color: WALL_MAT.color.getHexString(),
          roughness: WALL_MAT.roughness,
          envMapIntensity: WALL_MAT.envMapIntensity,
          map: WALL_MAT.map === getWallTexture() ? "wall" : "fallback",
          mapUuid: WALL_MAT.map ? WALL_MAT.map.uuid : null,
          mapColorSpace: WALL_MAT.map ? WALL_MAT.map.colorSpace : null,
        }
      : null,
    ceiling: ceilMat
      ? {
          color: ceilMat.color.getHexString(),
          roughness: ceilMat.roughness,
          mapColorSpace: ceilMat.map ? ceilMat.map.colorSpace : null,
          emissive: ceilMat.emissive.getHexString(),
          emissiveIntensity: ceilMat.emissiveIntensity,
        }
      : null,
    ceilingEmissive: CEILING_EMISSIVE,
    shadowBounds: SHADOW_BOUNDS,
    roomMatCount: Object.keys(ROOM_MATS).length,
    plates: plates,
    textureUuids: {
      paver: getPaverTexture().uuid,
      wall: getWallTexture().uuid,
      fallback: getFallbackTexture().uuid,
      ceiling: getCeilingTexture().uuid,
      outdoor: getOutdoorGroundTexture().uuid,
      families: Object.keys(FLOOR_FAMILIES).reduce(function (a, f) {
        a[f] = getFloorFamilyTexture(f).uuid;
        return a;
      }, {}),
    },
  };
}

function plateInfoSnapshot() {
  return {
    variant: PLATE_VARIANT,
    orbitOpacity: PLATE_VARIANT === "B" ? 1.0 : 0.92,
    orbitTransparent: PLATE_VARIANT !== "B",
    orbitMaterialPath: PLATE_VARIANT === "B" ? "opaque" : "transparent",
    defaultVariant: "B",
    diagnosticOverrides: true,
  };
}

function batchInfoSnapshot() {
  const clone = function (v) {
    return JSON.parse(JSON.stringify(v));
  };
  return {
    variant: BATCH_VARIANT,
    defaultVariant: BATCH_DEFAULT,
    productionDefault: BATCH_DEFAULT,
    rollbackVariant: BATCH.rollbackVariant,
    unrecognizedFallback: BATCH.unrecognizedFallback,
    diagnosticOverrides: true,
    diagnosticOnly: false,
    requestedBatch: DIAG.batchRaw,
    readOnce: true,
    mergeCalls: BATCH.mergeCalls,
    mergeMs: +BATCH.mergeMs.toFixed(3),
    mergedSourceGeometries: BATCH.mergedSourceGeometries,
    mergedMeshes: BATCH.mergedMeshes,
    sourceMeshesReplaced: BATCH.sourceMeshesReplaced,
    incompatibleGroups: BATCH.incompatibleGroups,
    fallbackMeshes: BATCH.fallbackMeshes,
    accentBatching: BATCH.accentBatching,
    ceiling: clone(BATCH.ceiling),
    outdoor: clone(BATCH.outdoor),
    floor: clone(BATCH.floor),
    floors: clone(BATCH.floors),
  };
}

function envInfoSnapshot() {
  return {
    eligible: ENV_STATE.eligible,
    software: ENV_STATE.software,
    reason: ENV_STATE.reason,
    rendererName: ENV_STATE.rendererName,
    vendorName: ENV_STATE.vendorName,
    webgl2: ENV_STATE.webgl2,
    generated: ENV_STATE.generated,
    pmremRuns: ENV_STATE.pmremRuns,
    generationCount: ENV_STATE.generationCount,
    initMs: ENV_STATE.initMs,
    backend: ENV_STATE.backend,
    lighting: ENV_STATE.lighting,
    textureUuid: ENV_STATE.textureUuid,
    initError: ENV_STATE.initError,
    environmentSet: !!(scene && scene.environment),
    environmentUuid: scene && scene.environment ? scene.environment.uuid : null,
  };
}

async function init() {
  renderTabs();
  renderLegend();
  renderStats();
  showLoading();

  /* let the browser paint the header/tabs/stats shell before the WebGL
     build blocks the main thread (PERF-06, pairs with removing the
     render-blocking font CSS) */
  await new Promise(function (r) {
    requestAnimationFrame(function () {
      setTimeout(r, 0);
    });
  });

  if (initGL()) {
    const EYE_H = 1.62;
    /* Stairwells (FIX-01, behavioural): the flights rise toward the next
       slab, but this storey is capped by the 2.7 m ceiling. The eye is
       clamped just under it (0.25 m of clearance covers the head bob and
       the near plane), and the ascent stops at maxGround — past that the
       steps ahead would enter the near plane. The stair prompts still
       change storey at the flight ends; retreat always stays free. */
    const STAIR_EYE_CAP = TOP - 0.25;
    walk = new WalkController(camera, renderer.domElement, {
      eye: EYE_H,
      floorY: PLATE_H,
      radius: 0.33,
      speed: 3.3,
      bounds: { minX: -35, maxX: 35, minZ: -17.5, maxZ: 17.5 },
      eyeCap: STAIR_EYE_CAP,
      maxGround: 2.0,
      /* the stair flights ramp upward, so the eye level follows them */
      groundY: function (x, z) {
        const list = walk.stairSurfaces;
        if (!list) return PLATE_H;
        let y = PLATE_H;
        for (let i = 0; i < list.length; i++) {
          const h = list[i].heightAt(x, z);
          if (h > y) y = h;
        }
        return y;
      },
      onLockChange: function (locked) {
        stage.classList.toggle("locked", locked);
      },
    });

    buildFloor(currentFloor);
    warmUpRenderer();
    animate();

    /* resize handling needs the renderer — active only after GL init */
    window.addEventListener("resize", onResize);
    if (window.ResizeObserver) new ResizeObserver(onResize).observe(stage);

    /* diagnostics: lets the walkthrough be probed from the console
       and by the automated checks */
    window.__mawar = {
      walk: walk,
      scene: scene,
      camera: camera,
      renderer: renderer, // draw/program counts for the checks (PERF)
      controls: controls,
      mode: function () {
        return mode;
      },
      setMode: setMode,
      selectFloor: selectFloor,
      /* VIS-01 diagnostics (read-only snapshot for tests/evidence) */
      get envInfo() {
        return envInfoSnapshot();
      },
      /* VIS-02 diagnostics (read-only snapshot for tests/evidence) */
      get surfaceInfo() {
        return surfaceInfoSnapshot();
      },
      get plateInfo() {
        return plateInfoSnapshot();
      },
      /* PERF-10 diagnostics (read-only snapshot for tests/evidence) */
      get batchInfo() {
        return batchInfoSnapshot();
      },
      /* diagnostics/tests: forget the last stair zone so the next
         trigger entry always shows the prompt */
      resetStairState: function () {
        promptKey = null;
        hideStairPrompt();
      },
    };
  } else {
    hideLoading(); // showFallback() already replaced the stage
  }
}

init();
