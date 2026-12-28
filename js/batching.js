/* ============================================================
   Blok Mawar — PERF-10 static geometry batching helpers
   ------------------------------------------------------------
   The query parameter ?batch=off|floor|zone is read once at
   initialization in js/app.js (DIAG).
   - Plain URL / missing parameter -> Variant B ("floor"), the
     owner-approved production default (whole-floor batching).
   - ?batch=off -> Variant A, the accepted control/rollback path
     (unmodified a0c6ae5 geometry).
   - ?batch=zone -> Variant C, the spatial-zone diagnostic alternative.
   - Any unrecognised value conservatively falls back to Variant A.

   Design rules:
   - Source geometries are freshly created per static piece, translated
     to world space (all batch targets live in world-aligned groups with
     identity transforms), then merged by material/rendering state.
   - Attributes are validated before merging; incompatible groups fall
     back to individual meshes without disposing their sources.
   - Merged geometries have valid bounding boxes/spheres and keep
     frustumCulled = true.
   - Shared materials are never disposed (keepMat = true on merged meshes);
     only the temporary source geometries are disposed after a successful
     merge.
   - No new materials, textures or shader programs are created here.
   ============================================================ */

import * as THREE from "three";
import { mergeGeometries } from "../vendor/BufferGeometryUtils.js";

export const BATCH_DEFAULT = "floor";
export const BATCH_ROLLBACK = "off";
export const BATCH_UNKNOWN_FALLBACK = "off";

/** Parse the ?batch= value. A missing or empty parameter resolves to the
 *  production default (Variant B / "floor"), never accidentally to A.
 *  Explicit ?batch=off keeps the Variant A rollback functional; anything
 *  unrecognised conservatively falls back to Variant A. */
export function parseBatchVariant(raw) {
  if (raw == null) return BATCH_DEFAULT;
  const v = String(raw).trim().toLowerCase();
  if (v === "") return BATCH_DEFAULT;
  if (v === "floor") return "floor";
  if (v === "zone") return "zone";
  if (v === "off") return "off";
  return BATCH_UNKNOWN_FALLBACK;
}

/** Recorder for PERF-10 diagnostics (read-only snapshot via __mawar). */
export function createBatchRecorder(variant) {
  return {
    variant: variant,
    defaultVariant: BATCH_DEFAULT,
    productionDefault: BATCH_DEFAULT,
    rollbackVariant: BATCH_ROLLBACK,
    unrecognizedFallback: BATCH_UNKNOWN_FALLBACK,
    diagnosticOverrides: true,
    diagnosticOnly: false,
    mergeCalls: 0,
    mergeMs: 0,
    mergedSourceGeometries: 0,
    mergedMeshes: 0,
    sourceMeshesReplaced: 0,
    incompatibleGroups: 0,
    fallbackMeshes: 0,
    /* transparent accent bands are never merged in any variant: merging
       them changed blended colours where bands overlap at corners/jambs */
    accentBatching: "unbatched-transparent-sorting",
    ceiling: {
      panels: 21,
      trims: 21,
      sourceMeshes: 43,
      slabMeshes: 1,
      panelMeshes: variant === "off" ? 21 : 0,
      trimMeshes: variant === "off" ? 21 : 0,
      zones: [],
      mergeMs: 0,
    },
    outdoor: {
      skylineBlocks: 26,
      groundMeshes: 1,
      sourceMeshes: 27,
      skylineMeshes: variant === "off" ? 26 : 0,
      zones: [],
      mergeMs: 0,
    },
    floor: {
      floorId: null,
      wallSource: 0,
      wallMeshes: 0,
      accentSource: 0,
      accentMeshes: 0,
      sourceStaticMeshes: 0,
      batchedStaticMeshes: 0,
      wallZones: 0,
      accentZones: 0,
      mergeMs: 0,
    },
    floors: {},
  };
}

/** Verify every geometry in the group shares compatible attributes
 *  before handing them to mergeGeometries(). */
export function attributesCompatible(geoms) {
  if (!geoms || !geoms.length) return false;
  const first = geoms[0];
  if (!first || !first.attributes || !first.attributes.position) return false;
  const attrNames = Object.keys(first.attributes).sort();
  const indexed = first.index !== null && first.index !== undefined;
  const hasMorph = Object.keys(first.morphAttributes || {}).length > 0;
  if (hasMorph) return false;
  for (let i = 0; i < geoms.length; i++) {
    const g = geoms[i];
    if (!g || !g.attributes || !g.attributes.position) return false;
    if ((g.index !== null && g.index !== undefined) !== indexed) return false;
    if (Object.keys(g.morphAttributes || {}).length > 0) return false;
    const names = Object.keys(g.attributes).sort();
    if (names.length !== attrNames.length) return false;
    for (let j = 0; j < names.length; j++) {
      if (names[j] !== attrNames[j]) return false;
      const a = g.attributes[names[j]];
      const b = first.attributes[attrNames[j]];
      if (!a || !b) return false;
      if (a.itemSize !== b.itemSize || a.normalized !== b.normalized) {
        return false;
      }
      if (a.array && b.array && a.array.constructor !== b.array.constructor) {
        return false;
      }
    }
  }
  return true;
}

function applyState(mesh, material, opts) {
  const o = opts || {};
  mesh.castShadow = !!o.castShadow;
  mesh.receiveShadow = !!o.receiveShadow;
  /* every merged mesh uses a shared/cached material — never dispose it */
  mesh.userData.keepMat = true;
  if (o.userData) Object.assign(mesh.userData, o.userData);
  /* built-in Three.js frustum culling stays enabled */
  mesh.frustumCulled = true;
  if (o.name) mesh.name = o.name;
}

/**
 * Add a group of world-space geometries to `group` as one merged mesh.
 * Returns the created mesh(es). On an incompatible/failed merge the
 * source geometries are kept and added individually (visual fallback).
 * Caller must pass fresh geometries (never a geometry shared with
 * another live mesh); on success they are disposed here.
 */
export function addBatchedGeometry(group, geoms, material, opts) {
  const o = opts || {};
  const rec = o.recorder || null;
  const list = (geoms || []).filter(Boolean);
  if (!list.length) return [];

  if (list.length === 1) {
    list[0].computeBoundingBox();
    list[0].computeBoundingSphere();
    const mesh = new THREE.Mesh(list[0], material);
    applyState(mesh, material, o);
    if (rec) rec.sourceMeshesReplaced += 1;
    group.add(mesh);
    return [mesh];
  }

  if (!attributesCompatible(list)) {
    if (rec) rec.incompatibleGroups++;
    return addFallback(group, list, material, o);
  }

  const t0 = performance.now();
  let merged = null;
  try {
    merged = mergeGeometries(list, false);
  } catch (_) {
    merged = null;
  }
  const dt = performance.now() - t0;
  if (!merged) {
    if (rec) rec.incompatibleGroups++;
    return addFallback(group, list, material, o);
  }

  merged.computeBoundingBox();
  merged.computeBoundingSphere();
  list.forEach(function (g) {
    try {
      g.dispose();
    } catch (_) {}
  });

  const mesh = new THREE.Mesh(merged, material);
  applyState(mesh, material, o);
  if (rec) {
    rec.mergeCalls++;
    rec.mergeMs += dt;
    rec.mergedSourceGeometries += list.length;
    rec.mergedMeshes += 1;
    rec.sourceMeshesReplaced += list.length;
  }
  group.add(mesh);
  return [mesh];
}

function addFallback(group, list, material, opts) {
  const rec = opts.recorder || null;
  const meshes = [];
  list.forEach(function (g) {
    const mesh = new THREE.Mesh(g, material);
    applyState(mesh, material, opts);
    group.add(mesh);
    meshes.push(mesh);
  });
  if (rec) rec.fallbackMeshes += meshes.length;
  return meshes;
}

/** Translate geometry to world space using float32 addition, matching
 *  the per-mesh model-matrix translation used by Variant A (avoids
 *  changing depth-tie outcomes on exact coplanar surfaces such as the
 *  accent bands' outer faces). */
export function translateGeometryWorld(geometry, x, y, z) {
  const fx = Math.fround(x),
    fy = Math.fround(y),
    fz = Math.fround(z);
  const pos = geometry.attributes.position;
  if (!pos) {
    geometry.translate(x, y, z);
    return geometry;
  }
  const arr = pos.array;
  for (let i = 0; i < arr.length; i += 3) {
    arr[i] = Math.fround(Math.fround(arr[i]) + fx);
    arr[i + 1] = Math.fround(Math.fround(arr[i + 1]) + fy);
    arr[i + 2] = Math.fround(Math.fround(arr[i + 2]) + fz);
  }
  pos.needsUpdate = true;
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  return geometry;
}

/** Convenience: box geometry in world coordinates (float32 translation). */
export function worldBox(w, h, d, x, y, z) {
  const g = new THREE.BoxGeometry(w, h, d);
  return translateGeometryWorld(g, x, y, z);
}
