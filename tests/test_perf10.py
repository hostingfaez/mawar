"""PERF-10 — static geometry batching variants (A/B/C).

Query variants (read once at init, no production UI):
- Variant B / plain URL / ?batch=floor: **production default** — whole-floor
  wall merge, merged ceiling trims/panels, merged skyline (accent bands
  intentionally unbatched — transparent sort parity; reported trade-off).
- Variant A / ?batch=off: control baseline/rollback, unmodified a0c6ae5
  geometry path.
- Variant C / ?batch=zone: spatial-zone wall merge, ceiling merged per
  spatial quadrant, skyline merged per 8 angular sectors.
- Missing/empty ?batch= resolves to Variant B; unrecognised values
  conservatively fall back to Variant A.

Covers the 20 PERF-10 automated requirements: variant loading, plain-URL
production-default retention (same geometry path as ?batch=floor), no
duplicate/missing static geometry (triangle + source counts), valid bounds,
expected mesh/draw reductions, compatible UV/normal/material assignments,
frustum culling enabled, no texture or material duplication, stable shader
programs, frozen shadow lifecycle (+ reduced shadow invalidation workload),
collision/stair data unchanged, room picking/selection, Walk selection glow
disabled, automatic Room Details, all-floor/mode transitions, bounded
resources, idle rendering, zero console/page errors, plate/sRGB diagnostics
and Variant A rollback.
"""

from playwright.sync_api import sync_playwright

from helpers import ARGS, URL

BASE = URL.split("?")[0]


def qurl(query):
    return BASE + ("&" if "?" in BASE else "?") + query


SCENE_JS = r"""async () => {
  const THREE = window.__THREE_P10 || await import('/vendor/three.module.js');
  window.__THREE_P10 = THREE;
  const m = window.__mawar, s = m.scene, r = m.renderer;
  s.updateMatrixWorld(true);
  const mats = new Set(), texs = new Set();
  let meshes = 0, lines = 0, frustumCulledFalse = 0, invalidBS = 0, nanPos = 0;
  let totalTris = 0, wallTris = 0, accentTris = 0, accentMeshes = 0;
  let panelTris = 0, panelMeshes = 0, trimTris = 0, trimMeshes = 0, slabMeshes = 0;
  let skylineTris = 0, skylineMeshes = 0, groundMeshes = 0;
  let wallMeshes = 0, roomPlates = 0;
  const batchGroups = {};
  const mergedChecks = [];
  const wallBoxes = [];
  let wallNormalMin = Infinity, wallNormalMax = -Infinity, wallUvNonFinite = 0;
  const accentProps = new Set();
  const ceilingMeshes = [];
  const skylineList = [];
  const shadowCasters = [];
  const tri = (g) => {
    if (!g) return 0;
    const n = g.index ? g.index.count : (g.attributes.position ? g.attributes.position.count : 0);
    return Math.round(n / 3);
  };
  s.traverse((o) => {
    if (!o.isMesh && !o.isLine && !o.isPoints) return;
    if (o.isMesh) meshes++; else if (o.isLine) lines++;
    if (o.isMesh && o.frustumCulled === false) frustumCulledFalse++;
    if (o.material) {
      const list = Array.isArray(o.material) ? o.material : [o.material];
      list.forEach((mat) => {
        if (!mat) return;
        mats.add(mat);
        ['map', 'emissiveMap'].forEach((slot) => { if (mat[slot] && mat[slot].isTexture) texs.add(mat[slot]); });
      });
    }
    if (!o.isMesh || !o.geometry || !o.material) return;
    const g = o.geometry;
    if (!g.boundingSphere) g.computeBoundingSphere();
    const bs = g.boundingSphere;
    if (!bs || !isFinite(bs.radius) || bs.radius <= 0) invalidBS++;
    const pos = g.attributes.position;
    if (pos) {
      for (let i = 0; i < pos.array.length; i++) { if (!isFinite(pos.array[i])) { nanPos++; break; } }
    }
    const t = tri(g);
    totalTris += t;
    const mat = o.material;
    const hex = mat.color ? mat.color.getHexString() : '';
    const em = mat.emissive ? mat.emissive.getHexString() : '';
    if (hex === 'f2f5fa' || hex === 'ede8dc') { wallMeshes++; wallTris += t; }
    if (mat.isMeshBasicMaterial && mat.transparent && Math.abs(mat.opacity - 0.62) < 1e-3) {
      accentMeshes++; accentTris += t;
      accentProps.add(mat.transparent + ':' + mat.opacity.toFixed(2) + ':' + mat.depthWrite);
    }
    if (em === 'fff0d2') { panelMeshes++; panelTris += t; ceilingMeshes.push(o); }
    if (hex === 'c3ccd8') { trimMeshes++; trimTris += t; ceilingMeshes.push(o); }
    if (em === 'c3d2e6') { slabMeshes++; ceilingMeshes.push(o); }
    if (mat.isMeshBasicMaterial && hex === '8794a6') { skylineMeshes++; skylineTris += t; skylineList.push(o); }
    if (g.type === 'PlaneGeometry' && g.parameters && g.parameters.width === 620) groundMeshes++;
    if (o.userData && o.userData.roomId && mat.userData && mat.userData.surfaceKey && String(mat.userData.surfaceKey).startsWith('plate')) roomPlates++;
    if (o.userData && o.userData.batchGroup) {
      const k = o.userData.batchGroup;
      batchGroups[k] = (batchGroups[k] || 0) + 1;
      if (!o.userData.batchCounted) {
        o.userData.batchCounted = true;
        const uv = g.attributes.uv, nrm = g.attributes.normal;
        let uvBad = 0, nMin = Infinity, nMax = -Infinity;
        if (uv) for (let i = 0; i < uv.array.length; i++) if (!isFinite(uv.array[i])) uvBad++;
        if (nrm) {
          for (let i = 0; i < nrm.array.length; i += 3) {
            const L = Math.hypot(nrm.array[i], nrm.array[i + 1], nrm.array[i + 2]);
            if (L < nMin) nMin = L; if (L > nMax) nMax = L;
          }
        }
        let bb = null;
        if (g.boundingBox) bb = {
          min: g.boundingBox.min.toArray().map((v) => +v.toFixed(3)),
          max: g.boundingBox.max.toArray().map((v) => +v.toFixed(3)),
        };
        mergedChecks.push({
          name: o.name, group: k, tris: t, uvBad: uvBad,
          normalMin: nMin === Infinity ? null : +nMin.toFixed(4),
          normalMax: nMax === -Infinity ? null : +nMax.toFixed(4),
          hasBBox: !!g.boundingBox, bbox: bb,
          frustumCulled: o.frustumCulled !== false,
          castShadow: !!o.castShadow, receiveShadow: !!o.receiveShadow,
          keepMat: !!o.userData.keepMat,
          sourceCount: o.userData.sourceCount || null,
          matSide: mat.side, matTransparent: !!mat.transparent,
          matColor: hex, matEmissive: em,
          zone: o.userData.batchZone || null,
        });
        if (k === 'walls') {
          wallBoxes.push({ name: o.name, bbox: bb, tris: t, sourceCount: o.userData.sourceCount });
          if (nrm) { wallNormalMin = Math.min(wallNormalMin, nMin); wallNormalMax = Math.max(wallNormalMax, nMax); }
          if (uv) wallUvNonFinite += uvBad;
        }
      }
    }
    if (o.castShadow) shadowCasters.push({ group: o.userData.batchGroup || null, name: o.name || null });
  });
  let key = null;
  s.traverse((o) => { if (o.isDirectionalLight && o.castShadow) key = o; });
  const si = m.surfaceInfo;
  const sceneEnv = {
    batchInfo: JSON.parse(JSON.stringify(m.batchInfo)),
    plateInfo: JSON.parse(JSON.stringify(m.plateInfo)),
    surfaceWall: si.wall,
    ceilingEmissive: si.ceilingEmissive,
    ceilingMatEmissive: si.ceiling ? si.ceiling.emissiveIntensity : null,
    ceilingMapCs: si.ceiling ? si.ceiling.mapColorSpace : null,
    srgb: si.srgb,
  };
  return {
    meshes, lines, totalTris, wallTris, wallMeshes, accentTris, accentMeshes,
    panelTris, panelMeshes, trimTris, trimMeshes, slabMeshes,
    skylineTris, skylineMeshes, groundMeshes, roomPlates,
    labels: document.querySelectorAll('.room-label').length,
    frustumCulledFalse, invalidBS, nanPos,
    batchGroups, mergedChecks, wallBoxes,
    wallNormalMin: wallNormalMin === Infinity ? null : +wallNormalMin.toFixed(4),
    wallNormalMax: wallNormalMax === -Infinity ? null : +wallNormalMax.toFixed(4),
    wallUvNonFinite,
    accentProps: Array.from(accentProps),
    materials: mats.size, textures: texs.size,
    programs: r.info.programs ? r.info.programs.length : null,
    memory: { geometries: r.info.memory.geometries, textures: r.info.memory.textures },
    shadow: key ? {
      auto: r.shadowMap.autoUpdate, enabled: r.shadowMap.enabled, type: r.shadowMap.type,
      map: [key.shadow.mapSize.x, key.shadow.mapSize.y],
      bounds: [key.shadow.camera.left, key.shadow.camera.right, key.shadow.camera.top, key.shadow.camera.bottom],
      bias: key.shadow.bias, normalBias: key.shadow.normalBias,
    } : null,
    ceilingProps: ceilingMeshes.slice(0, 3).map((o) => ({
      emissive: o.material.emissive ? o.material.emissive.getHexString() : null,
      ei: o.material.emissiveIntensity != null ? +o.material.emissiveIntensity.toFixed(2) : null,
      cast: !!o.castShadow, recv: !!o.receiveShadow, frustumCulled: o.frustumCulled !== false,
    })),
    skylineProps: skylineList.slice(0, 2).map((o) => ({
      color: o.material.color.getHexString(),
      cast: !!o.castShadow, recv: !!o.receiveShadow, frustumCulled: o.frustumCulled !== false,
    })),
    ...sceneEnv,
  };
}"""

MEASURE_ORBIT_JS = r"""() => {
  const m = window.__mawar, r = m.renderer, s = m.scene, c = m.camera;
  // render 2 frames to settle shadow/state, then read the next frame
  r.render(s, c); r.render(s, c);
  r.render(s, c);
  return { draws: r.info.render.calls, tris: r.info.render.triangles, programs: r.info.programs.length };
}"""

PLATES_JS = r"""() => {
  const out = [];
  window.__mawar.scene.traverse((o) => {
    if (!o.isMesh || !o.material || !o.userData || !o.userData.roomId) return;
    const mat = o.material;
    const sk = mat.userData && mat.userData.surfaceKey;
    if (!sk || !String(sk).startsWith('plate')) return;
    out.push({
      roomId: o.userData.roomId, surfaceKey: sk, transparent: mat.transparent,
      opacity: +mat.opacity.toFixed(3), color: mat.color.getHexString(),
      emissive: mat.emissive.getHexString(), ei: +mat.emissiveIntensity.toFixed(3),
      mapUuid: mat.map ? mat.map.uuid : null, mapCs: mat.map ? mat.map.colorSpace : null,
      roughness: +mat.roughness.toFixed(3), family: o.userData.finishFamily,
    });
  });
  return out;
}"""

WALK_STATE_JS = r"""() => {
  const m = window.__mawar, w = m.walk;
  const rects = (w.roomRects || []).map((r) => ({ id: r.id, rect: r.rect }));
  const trigs = (w.stairTriggers || []).map((t) => ({
    id: t.id, coreKey: t.coreKey || t.id,
    up: [t.up.x, t.up.z], down: [t.down.x, t.down.z],
    land: t.land ? [t.land.x, t.land.z, t.land.yaw] : null,
  }));
  const probes = [[0, 0], [-20, 6], [12, -8], [26, 12]];
  const resolved = probes.map(([x, z]) => w._resolve(x, z).map((v) => +v.toFixed(4)));
  const samples = probes.map(([x, z]) => +w.floorAt(x, z).toFixed(4));
  return {
    colliders: w.count, roomRects: rects, triggers: trigs, resolved, groundSamples: samples,
    stairSurfaces: (w.stairSurfaces || []).length,
    bounds: w.bounds,
  };
}"""


def label_point(page, name):
    return page.evaluate(
        """(name) => {
            const el = Array.from(document.querySelectorAll('.room-label'))
              .find((e) => e.textContent === name && e.style.display !== 'none');
            if (!el) return null;
            return { x: parseFloat(el.style.left), y: parseFloat(el.style.top) };
        }""",
        name,
    )


def open_variant(b, query, errors_out=None):
    ctx = b.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    errors, console_errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda m: console_errors.append(m.text) if m.type == "error" else None,
    )
    page.goto(BASE + query if query else BASE)
    page.wait_for_function("window.__mawar && window.__mawar.renderer", timeout=30000)
    page.wait_for_timeout(650)
    if errors_out is not None:
        errors_out.append((query, errors, console_errors))
    return ctx, page, errors, console_errors


def run():
    from helpers import Check

    c = Check("PERF10")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)

        probes = {}
        err_log = []
        # open each diagnostic variant + plain URL
        pages = {}
        for key, query in [
            ("plain", ""),
            ("A", "?batch=off"),
            ("B", "?batch=floor"),
            ("C", "?batch=zone"),
        ]:
            ctx, page, errors, cerr = open_variant(b, query, err_log)
            pages[key] = (ctx, page)
            sc = page.evaluate(SCENE_JS)
            # settle orbit ground and read draws / tris
            meas = page.evaluate(MEASURE_ORBIT_JS)
            probes[key] = {"scene": sc, "orbit": meas, "errors": errors, "cerr": cerr}

        # 1. all three variants load correctly + plain URL default = B
        c.ok(
            all(
                probes[k]["scene"]["batchInfo"]["variant"] == exp
                for k, exp in [
                    ("plain", "floor"),
                    ("A", "off"),
                    ("B", "floor"),
                    ("C", "zone"),
                ]
            )
            and all(
                probes[k]["scene"]["batchInfo"]["defaultVariant"] == "floor"
                and probes[k]["scene"]["batchInfo"]["productionDefault"] == "floor"
                and probes[k]["scene"]["batchInfo"]["rollbackVariant"] == "off"
                and probes[k]["scene"]["batchInfo"]["unrecognizedFallback"] == "off"
                and probes[k]["scene"]["batchInfo"]["diagnosticOverrides"] is True
                for k in ["plain", "A", "B", "C"]
            ),
            "PERF-10.1: variants load correctly; plain URL and ?batch=floor resolve to production default B",
            {k: probes[k]["scene"]["batchInfo"]["variant"] for k in probes},
        )
        c.ok(
            probes["plain"]["scene"]["batchInfo"]["variant"] == "floor"
            and probes["B"]["scene"]["batchInfo"]["variant"] == "floor"
            and probes["plain"]["orbit"] == probes["B"]["orbit"]
            and probes["plain"]["scene"]["meshes"] == probes["B"]["scene"]["meshes"]
            and probes["plain"]["scene"]["totalTris"]
            == probes["B"]["scene"]["totalTris"]
            and probes["plain"]["orbit"]["draws"] == 188
            and probes["plain"]["scene"]["meshes"] == 183
            and probes["plain"]["scene"]["wallMeshes"] == 1
            and probes["plain"]["scene"]["batchInfo"]["mergeCalls"] > 0
            and probes["plain"]["scene"]["batchInfo"]["floor"]["wallSource"]
            == probes["B"]["scene"]["batchInfo"]["floor"]["wallSource"]
            and probes["plain"]["scene"]["batchInfo"]["floor"]["wallMeshes"] == 1,
            "PERF-10.2: plain URL uses production Variant B and the same geometry path as ?batch=floor",
            (probes["plain"]["orbit"], probes["B"]["orbit"]),
        )
        c.ok(
            probes["plain"]["orbit"]["draws"] != probes["A"]["orbit"]["draws"]
            and probes["A"]["scene"]["batchInfo"]["variant"] == "off",
            "PERF-10.2a: explicit ?batch=off remains the distinct Variant A rollback path",
            (probes["plain"]["orbit"], probes["A"]["orbit"]),
        )
        c.ok(
            probes["A"]["orbit"]["draws"] == 253
            and probes["A"]["orbit"]["tris"] == 47412
            and probes["A"]["scene"]["meshes"] == 313
            and probes["A"]["scene"]["wallMeshes"] == 66
            and probes["A"]["scene"]["panelMeshes"] == 21
            and probes["A"]["scene"]["trimMeshes"] == 21
            and probes["A"]["scene"]["skylineMeshes"] == 26
            and probes["A"]["scene"]["batchInfo"]["mergeCalls"] == 0,
            "PERF-10.2b: Variant A reproduces accepted a0c6ae5 counts (253 draws, 47,412 tris, 313 meshes)",
            (probes["A"]["orbit"], probes["A"]["scene"]["meshes"]),
        )

        # 3. no duplicate / missing static geometry (same triangles & source counts)
        tri_keys = [
            "totalTris",
            "wallTris",
            "accentTris",
            "panelTris",
            "trimTris",
            "skylineTris",
        ]
        tris_equal = all(
            probes["A"]["scene"][k]
            == probes["B"]["scene"][k]
            == probes["C"]["scene"][k]
            for k in tri_keys
        )
        c.ok(
            tris_equal
            and probes["A"]["scene"]["totalTris"] > 40000
            and probes["A"]["scene"]["panelTris"] == 252
            and probes["A"]["scene"]["trimTris"] == 252
            and probes["A"]["scene"]["skylineTris"] == 312
            and all(
                probes[k]["scene"]["accentMeshes"]
                == probes["A"]["scene"]["accentMeshes"]
                for k in ["B", "C"]
            ),
            "PERF-10.3: no duplicate/missing static geometry — triangle totals and accent sources identical across A/B/C",
            {k: {t: probes[k]["scene"][t] for t in tri_keys} for k in ["A", "B", "C"]},
        )
        c.ok(
            probes["B"]["scene"]["batchInfo"]["floor"]["wallSource"]
            == probes["C"]["scene"]["batchInfo"]["floor"]["wallSource"]
            == probes["A"]["scene"]["wallMeshes"]
            and probes["A"]["scene"]["batchInfo"]["ceiling"]["panels"] == 21
            and probes["A"]["scene"]["batchInfo"]["ceiling"]["trims"] == 21
            and probes["A"]["scene"]["batchInfo"]["outdoor"]["skylineBlocks"] == 26
            and probes["A"]["scene"]["batchGroups"].get("accents", 0) == 0
            and all(
                probes[k]["scene"]["batchGroups"].get("accents", 0) == 0
                for k in ["B", "C"]
            ),
            "PERF-10.3b: source counts preserved; transparent accents deliberately unbatched",
            {
                k: {
                    "floor": probes[k]["scene"]["batchInfo"]["floor"],
                    "groups": probes[k]["scene"]["batchGroups"],
                }
                for k in ["A", "B", "C"]
            },
        )

        # 4. valid bounds / no invalid spheres / no NaN
        c.ok(
            all(
                probes[k]["scene"]["invalidBS"] == 0
                and probes[k]["scene"]["nanPos"] == 0
                and all(
                    m["hasBBox"]
                    and m["bbox"]
                    and m["bbox"]["min"][0] <= m["bbox"]["max"][0]
                    for m in probes[k]["scene"]["mergedChecks"]
                )
                for k in ["A", "B", "C"]
            ),
            "PERF-10.4: valid bounding boxes/spheres, no NaN positions in any variant",
            {
                k: (probes[k]["scene"]["invalidBS"], probes[k]["scene"]["nanPos"])
                for k in probes
            },
        )

        # 5. expected batching / mesh-count reductions + frustum granularity
        a, bb, cc = (probes[k] for k in ["A", "B", "C"])
        c.ok(
            bb["orbit"]["draws"] < a["orbit"]["draws"] * 0.8
            and cc["orbit"]["draws"] < a["orbit"]["draws"] * 0.85
            and bb["scene"]["meshes"] < cc["scene"]["meshes"] < a["scene"]["meshes"]
            and bb["scene"]["wallMeshes"] == 1
            and bb["scene"]["panelMeshes"] == 1
            and bb["scene"]["trimMeshes"] == 1
            and bb["scene"]["skylineMeshes"] == 1
            and cc["scene"]["panelMeshes"] == 4
            and cc["scene"]["trimMeshes"] == 4
            and cc["scene"]["skylineMeshes"] == 8
            and 1 < cc["scene"]["wallMeshes"] < a["scene"]["wallMeshes"],
            "PERF-10.5: expected batching reductions (Orbit draws %d/%d/%d; meshes %d/%d/%d)"
            % (
                a["orbit"]["draws"],
                bb["orbit"]["draws"],
                cc["orbit"]["draws"],
                a["scene"]["meshes"],
                bb["scene"]["meshes"],
                cc["scene"]["meshes"],
            ),
            {
                "orbit": {k: probes[k]["orbit"] for k in ["A", "B", "C"]},
                "wallMeshes": {
                    k: probes[k]["scene"]["wallMeshes"] for k in ["A", "B", "C"]
                },
                "ceiling": {
                    k: (
                        probes[k]["scene"]["panelMeshes"],
                        probes[k]["scene"]["trimMeshes"],
                    )
                    for k in ["A", "B", "C"]
                },
                "skyline": {
                    k: probes[k]["scene"]["skylineMeshes"] for k in ["A", "B", "C"]
                },
            },
        )

        # zone granularity: zone wall batches are room-bounded; floor wall spans floor
        def max_extent(boxes):
            ex = 0.0
            for w in boxes:
                if w.get("bbox"):
                    mn, mx = w["bbox"]["min"], w["bbox"]["max"]
                    ex = max(ex, mx[0] - mn[0], mx[2] - mn[2])
            return round(ex, 2)

        c.ok(
            max_extent(cc["scene"]["wallBoxes"]) < max_extent(bb["scene"]["wallBoxes"])
            and max_extent(bb["scene"]["wallBoxes"]) > 60
            and max_extent(cc["scene"]["wallBoxes"]) < 40,
            "PERF-10.5b: spatial-zone walls stay room/core-bounded (frustum granularity preserved)",
            (
                max_extent(bb["scene"]["wallBoxes"]),
                max_extent(cc["scene"]["wallBoxes"]),
            ),
        )

        # 6. compatible UVs, normals, material assignments
        c.ok(
            all(
                probes[k]["scene"]["wallNormalMin"] is not None
                and probes[k]["scene"]["wallNormalMax"] is not None
                and 0.99 <= probes[k]["scene"]["wallNormalMin"]
                and probes[k]["scene"]["wallNormalMax"] <= 1.01
                and probes[k]["scene"]["wallUvNonFinite"] == 0
                and all(m["uvBad"] == 0 for m in probes[k]["scene"]["mergedChecks"])
                and all(
                    (m["normalMin"] is None or 0.99 <= m["normalMin"])
                    and (m["normalMax"] is None or m["normalMax"] <= 1.01)
                    for m in probes[k]["scene"]["mergedChecks"]
                )
                for k in ["B", "C"]
            ),
            "PERF-10.6: merged wall/ceiling/skyline geometries keep valid world-scale UVs and unit normals",
            {
                k: (
                    probes[k]["scene"]["wallNormalMin"],
                    probes[k]["scene"]["wallNormalMax"],
                    probes[k]["scene"]["wallUvNonFinite"],
                )
                for k in ["B", "C"]
            },
        )
        wall_props_ok = True
        for k in ["A", "B", "C"]:
            s = probes[k]["scene"]
            if not (
                s["surfaceWall"]["color"] == "f2f5fa"
                and abs(s["surfaceWall"]["roughness"] - 0.66) < 1e-6
                and s["surfaceWall"]["envMapIntensity"] == 0.55
                and s["ceilingEmissive"] == 0.82
                and s["ceilingMatEmissive"] == 0.82
                and s["ceilingMapCs"] == "srgb"
                and s["accentProps"]
                and all(p == "true:0.62:true" for p in s["accentProps"])
                and all(
                    m["matTransparent"] is False
                    for m in s["mergedChecks"]
                    if m["group"] == "walls"
                )
                and all(
                    m["castShadow"] is True and m["receiveShadow"] is True
                    for m in s["mergedChecks"]
                    if m["group"] == "walls"
                )
                and all(
                    m["castShadow"] is False and m["receiveShadow"] is False
                    for m in s["mergedChecks"]
                    if m["group"]
                    in ("ceiling-panel", "ceiling-trim", "outdoor-skyline")
                )
                and all(
                    m["matColor"] == "8794a6"
                    for m in s["mergedChecks"]
                    if m["group"] == "outdoor-skyline"
                )
                and all(m["keepMat"] is True for m in s["mergedChecks"])
            ):
                wall_props_ok = False
        c.ok(
            wall_props_ok,
            "PERF-10.6b: material assignments, opacity/side state and shadow flags preserved on merged meshes",
            {k: probes[k]["scene"]["mergedChecks"][:2] for k in ["B", "C"]},
        )

        # 7. frustum culling remains enabled everywhere
        c.ok(
            all(
                probes[k]["scene"]["frustumCulledFalse"] == 0
                and all(
                    m["frustumCulled"] is True
                    for m in probes[k]["scene"]["mergedChecks"]
                )
                for k in ["A", "B", "C"]
            ),
            "PERF-10.7: frustumCulled stays enabled on every mesh including merged batches",
            {k: probes[k]["scene"]["frustumCulledFalse"] for k in probes},
        )

        # 8. no unnecessary texture/material duplication
        c.ok(
            len({probes[k]["scene"]["materials"] for k in ["A", "B", "C"]}) == 1
            and len({probes[k]["scene"]["textures"] for k in ["A", "B", "C"]}) == 1
            and probes["A"]["scene"]["materials"] == 69
            and probes["A"]["scene"]["textures"] == 10
            and len({probes[k]["scene"]["memory"]["textures"] for k in ["A", "B", "C"]})
            == 1
            and probes["A"]["scene"]["memory"]["textures"] == 15,
            "PERF-10.8: scene material/texture counts unchanged across variants (no duplication)",
            {
                k: (
                    probes[k]["scene"]["materials"],
                    probes[k]["scene"]["textures"],
                    probes[k]["scene"]["memory"]["textures"],
                )
                for k in ["A", "B", "C"]
            },
        )

        # 9-10. shader stability + frozen shadow lifecycle + reduced shadow workload
        c.ok(
            all(probes[k]["scene"]["programs"] == 14 for k in ["A", "B", "C"])
            and all(
                probes[k]["scene"]["shadow"] is not None
                and probes[k]["scene"]["shadow"]["auto"] is False
                and probes[k]["scene"]["shadow"]["enabled"] is True
                and probes[k]["scene"]["shadow"]["map"] == [2048, 2048]
                and probes[k]["scene"]["shadow"]["bounds"] == [-41, 41, 34.5, -34.5]
                for k in ["A", "B", "C"]
            ),
            "PERF-10.9: 14 shader programs at init; 2048/82x69 frozen shadow state preserved in all variants",
            {
                k: (probes[k]["scene"]["programs"], probes[k]["scene"]["shadow"])
                for k in ["A", "B", "C"]
            },
        )

        # shadow workload + invalidation per variant on a live page
        shadow_work = {}
        for k in ["A", "B", "C"]:
            page = pages[k][1]
            page.evaluate(
                """() => {
                    const r = window.__mawar.renderer;
                    if (r.__p10Count) return;
                    r.__p10Count = true;
                    const orig = r.render.bind(r);
                    window.__p10Frames = [];
                    r.render = function (s, c) {
                        const t0 = performance.now();
                        const n = orig(s, c);
                        window.__p10Frames.push({ dur: performance.now() - t0, calls: r.info.render.calls, shadow: r.shadowMap.needsUpdate });
                        return n;
                    };
                }"""
            )
            page.evaluate(
                "() => { window.__p10Frames.length = 0; window.__mawar.selectFloor('first'); }"
            )
            page.wait_for_timeout(450)
            frames = page.evaluate(
                "() => window.__p10Frames.slice(0, 8).map((f) => ({ dur: +f.dur.toFixed(2), calls: f.calls }))"
            )
            # shadow pass = first frame after switch has more GL calls than later frames
            gl = page.evaluate(
                """async () => {
                    const THREE = await import('/vendor/three.module.js');
                    return true;
                }"""
            )
            page.evaluate("() => window.__mawar.selectFloor('ground')")
            page.wait_for_timeout(350)
            shadow_work[k] = {
                "firstFrameDur": frames[0]["dur"] if frames else None,
                "frames": frames,
            }
        # shadow pass draw reduction measured through GL counter in dedicated contexts
        shadow_counts = {}
        for k, query in [
            ("A", "?batch=off"),
            ("B", "?batch=floor"),
            ("C", "?batch=zone"),
        ]:
            ctx = b.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            page.add_init_script(
                """(() => {
                    const S = (window.__glP10 = { calls: 0, tris: 0 });
                    const orig = HTMLCanvasElement.prototype.getContext;
                    HTMLCanvasElement.prototype.getContext = function (type) {
                        const ctx = orig.apply(this, arguments);
                        if (ctx && (type === 'webgl2' || type === 'webgl') && !ctx.__gP10) {
                            ctx.__gP10 = true;
                            ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced', 'drawRangeElements'].forEach((n) => {
                                const fn = ctx[n];
                                if (typeof fn === 'function') ctx[n] = function (mode, count, ...rest) {
                                    S.calls++;
                                    if (mode === 4) S.tris += count / 3;
                                    else if (mode === 5 || mode === 6) S.tris += Math.max(0, count - 2);
                                    return fn.apply(ctx, arguments);
                                };
                            });
                        }
                        return ctx;
                    };
                })()"""
            )
            page.goto(BASE + query)
            page.wait_for_function(
                "window.__mawar && window.__mawar.renderer", timeout=30000
            )
            page.wait_for_timeout(650)
            r = page.evaluate(
                """() => {
                    const m = window.__mawar, r = m.renderer, s = m.scene, c = m.camera;
                    const gl = window.__glP10;
                    window.requestAnimationFrame = () => 0;
                    return new Promise((resolve) => {
                        setTimeout(() => {
                            gl.calls = 0; gl.tris = 0;
                            r.shadowMap.needsUpdate = true;
                            const orig = r.render.bind(r);
                            orig(s, c);
                            const totalCalls = gl.calls, totalTris = gl.tris;
                            const mainCalls = r.info.render.calls;
                            const mainTris = r.info.render.triangles;
                            const consumed = r.shadowMap.needsUpdate;
                            const steady = [];
                            for (let i = 0; i < 3; i++) { r.shadowMap.needsUpdate = false; orig(s, c); steady.push(r.info.render.calls); }
                            resolve({
                                totalCalls, mainCalls, shadowCalls: totalCalls - mainCalls,
                                totalTris: Math.round(totalTris), mainTris,
                                shadowTris: Math.round(totalTris - mainTris),
                                consumed, steady, autoUpdate: r.shadowMap.autoUpdate,
                            });
                        }, 80);
                    });
                }"""
            )
            shadow_counts[k] = r
            ctx.close()
        c.ok(
            all(
                shadow_counts[k]["autoUpdate"] is False
                and shadow_counts[k]["consumed"] is False
                and shadow_counts[k]["shadowCalls"] > 20
                and all(
                    x == shadow_counts[k]["mainCalls"]
                    for x in shadow_counts[k]["steady"]
                )
                for k in ["A", "B", "C"]
            )
            and shadow_counts["B"]["shadowCalls"] < shadow_counts["A"]["shadowCalls"]
            and shadow_counts["C"]["shadowCalls"] < shadow_counts["A"]["shadowCalls"]
            and shadow_counts["B"]["shadowTris"] == shadow_counts["A"]["shadowTris"]
            and shadow_counts["C"]["shadowTris"] == shadow_counts["A"]["shadowTris"]
            and shadow_work["B"]["frames"]
            and shadow_work["C"]["frames"],
            "PERF-10.10: frozen shadow map invalidates once per change; shadow-pass calls reduced (%d/%d/%d), triangles unchanged"
            % (
                shadow_counts["A"]["shadowCalls"],
                shadow_counts["B"]["shadowCalls"],
                shadow_counts["C"]["shadowCalls"],
            ),
            shadow_counts,
        )

        # 11. collision/stair data unchanged + walk state across variants
        walk_states = {}
        for k in ["A", "B", "C"]:
            page = pages[k][1]
            page.evaluate("() => window.__mawar.setMode('walk')")
            page.wait_for_timeout(350)
            ws = {}
            for fid in ["ground", "first", "second", "third"]:
                page.evaluate("(f) => window.__mawar.selectFloor(f)", fid)
                page.wait_for_timeout(180)
                ws[fid] = page.evaluate(WALK_STATE_JS)
            page.evaluate("() => window.__mawar.selectFloor('ground')")
            page.wait_for_timeout(200)
            walk_states[k] = ws
        same_walk = all(
            walk_states["A"][fid] == walk_states["B"][fid] == walk_states["C"][fid]
            for fid in ["ground", "first", "second", "third"]
        )
        c.ok(
            same_walk
            and walk_states["A"]["ground"]["colliders"] > 200
            and all(
                walk_states[k]["ground"]["colliders"]
                == walk_states["A"]["ground"]["colliders"]
                and len(walk_states[k]["ground"]["roomRects"]) >= 6
                and len(walk_states[k]["ground"]["triggers"]) >= 2
                and all(
                    t["land"] is not None for t in walk_states[k]["ground"]["triggers"]
                )
                for k in ["A", "B", "C"]
            ),
            "PERF-10.11: collision colliders, room rects, stair triggers and landings are identical across variants",
            {k: walk_states[k]["ground"]["colliders"] for k in ["A", "B", "C"]},
        )

        # 12. room picking & selection + 13/14. Walk room details + zero floor glow
        orbit_sel = {}
        walk_room = {}
        for k in ["A", "B", "C"]:
            page = pages[k][1]
            page.evaluate("() => window.__mawar.setMode('orbit')")
            page.evaluate("() => window.__mawar.selectFloor('ground')")
            page.evaluate("() => document.getElementById('zoomReset').click()")
            page.wait_for_timeout(350)
            pt = label_point(page, "Open Access Computer Lab 1")
            box = page.locator("#stage").bounding_box()
            ok_hover = ok_click = ok_reset = False
            if pt:
                page.mouse.move(box["x"] + pt["x"], box["y"] + pt["y"])
                page.wait_for_timeout(300)
                hp = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
                ok_hover = (
                    abs(hp["g-lab1"]["ei"] - 0.3) < 1e-6
                    and abs(hp["g-lab2"]["ei"]) < 1e-6
                    and page.evaluate(
                        "() => !!document.querySelector('.room-label.hover')"
                    )
                )
                page.mouse.click(box["x"] + pt["x"], box["y"] + pt["y"])
                page.wait_for_timeout(350)
                sp = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
                panel = page.locator("#panelBody .room-name").inner_text()
                ok_click = (
                    abs(sp["g-lab1"]["ei"] - 0.55) < 1e-6
                    and "Open Access Computer Lab 1" in panel
                    and page.evaluate(
                        "() => !!document.querySelector('.room-label.active')"
                    )
                )
                page.evaluate("() => document.getElementById('panelClose').click()")
                page.mouse.move(5, 5)
                page.wait_for_timeout(250)
                rp = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
                ok_reset = (
                    abs(rp["g-lab1"]["ei"]) < 1e-6
                    and abs(rp["g-lab1"]["opacity"] - 1.0) < 1e-6
                )
            orbit_sel[k] = (ok_hover, ok_click, ok_reset)

            # Walk: automatic Room Details + zero floor emissive + stable floor material
            page.evaluate("() => window.__mawar.setMode('walk')")
            page.wait_for_timeout(350)
            page.evaluate("() => window.__mawar.selectFloor('first')")
            page.wait_for_timeout(300)
            rects = page.evaluate(
                """() => {
                    const rr = window.__mawar.walk.roomRects;
                    return {
                        off: rr.find((r) => r.id === 'f-offices').rect,
                        sem: rr.find((r) => r.id === 'f-seminar').rect,
                    };
                }"""
            )
            page.evaluate(
                "(r) => window.__mawar.walk.spawn((r.x1+r.x2)/2, (r.z1+r.z2)/2, 0, -0.05)",
                rects["off"],
            )
            page.wait_for_timeout(350)
            off_panel = page.locator("#panelBody .room-name").inner_text()
            pre = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}["f-seminar"]
            page.evaluate(
                "(r) => window.__mawar.walk.spawn((r.x1+r.x2)/2, (r.z1+r.z2)/2, 0, -0.05)",
                rects["sem"],
            )
            page.wait_for_timeout(400)
            sem_panel = page.locator("#panelBody .room-name").inner_text()
            post_plates = page.evaluate(PLATES_JS)
            post = {x["roomId"]: x for x in post_plates}["f-seminar"]
            stable_fields = [
                "surfaceKey",
                "transparent",
                "color",
                "opacity",
                "mapUuid",
                "roughness",
                "emissive",
                "ei",
                "family",
            ]
            stable = all(pre[f] == post[f] for f in stable_fields)
            walk_room[k] = {
                "off_panel": off_panel,
                "sem_panel": sem_panel,
                "all_zero": all(p["ei"] == 0.0 for p in post_plates),
                "stable": stable,
                "pre": pre,
                "post": post,
            }
            page.evaluate("() => window.__mawar.setMode('orbit')")
            page.wait_for_timeout(300)
        c.ok(
            all(all(v) for v in orbit_sel.values()),
            "PERF-10.12: Orbit hover, room picking, Room Details panel and reset work in A/B/C",
            orbit_sel,
        )
        c.ok(
            all(
                "Office" in walk_room[k]["off_panel"]
                and walk_room[k]["sem_panel"] == "Seminar Room"
                and walk_room[k]["all_zero"]
                and walk_room[k]["stable"]
                for k in ["A", "B", "C"]
            ),
            "PERF-10.13/14: automatic Room Details update in Walk; floor selection glow stays 0; material stable",
            {
                k: (
                    walk_room[k]["sem_panel"],
                    walk_room[k]["all_zero"],
                    walk_room[k]["stable"],
                )
                for k in ["A", "B", "C"]
            },
        )

        # 15. all four floors + mode transitions + 16. bounded resources + 17. idle
        stability = {}
        for k in ["A", "B", "C"]:
            page = pages[k][1]
            page.evaluate("() => window.__mawar.setMode('orbit')")
            page.evaluate("() => window.__mawar.selectFloor('ground')")
            page.wait_for_timeout(250)
            before = page.evaluate(SCENE_JS)
            # mode cycles + floor switches
            progs = []
            for _ in range(3):
                page.evaluate("() => window.__mawar.setMode('walk')")
                page.wait_for_timeout(150)
                progs.append(
                    page.evaluate("() => window.__mawar.renderer.info.programs.length")
                )
                page.evaluate("() => window.__mawar.setMode('orbit')")
                page.wait_for_timeout(120)
                progs.append(
                    page.evaluate("() => window.__mawar.renderer.info.programs.length")
                )
            floor_draws = {}
            for i in range(12):
                fid = ["first", "second", "third", "ground"][i % 4]
                page.evaluate("(f) => window.__mawar.selectFloor(f)", fid)
                page.wait_for_timeout(110)
                if i < 4:
                    floor_draws[fid] = page.evaluate(MEASURE_ORBIT_JS)["draws"]
            page.evaluate("() => window.__mawar.selectFloor('ground')")
            page.wait_for_timeout(250)
            after = page.evaluate(SCENE_JS)
            # idle orbit renders ~0
            page.evaluate(
                """() => {
                    const r = window.__mawar.renderer;
                    if (r.__p10Idle) return;
                    r.__p10Idle = true;
                    window.__p10IdleN = 0;
                    const orig = r.render.bind(r);
                    r.render = function (s, c) { window.__p10IdleN++; return orig(s, c); };
                }"""
            )
            page.wait_for_timeout(250)
            page.evaluate("() => { window.__p10IdleN = 0; }")
            page.wait_for_timeout(1200)
            idle = page.evaluate("() => window.__p10IdleN")
            stability[k] = {
                "progs": progs,
                "floorDraws": floor_draws,
                "idle": idle,
                "before": {
                    "memory": before["memory"],
                    "programs": before["programs"],
                    "materials": before["materials"],
                    "textures": before["textures"],
                    "meshes": before["meshes"],
                    "totalTris": before["totalTris"],
                },
                "after": {
                    "memory": after["memory"],
                    "programs": after["programs"],
                    "materials": after["materials"],
                    "textures": after["textures"],
                    "meshes": after["meshes"],
                    "totalTris": after["totalTris"],
                },
            }
        c.ok(
            all(
                all(p == 14 for p in stability[k]["progs"])
                and all(v > 0 for v in stability[k]["floorDraws"].values())
                and len(stability[k]["floorDraws"]) == 4
                for k in ["A", "B", "C"]
            ),
            "PERF-10.15: all four floors render and mode/floor transitions keep 14 programs flat",
            {k: stability[k]["progs"][:4] for k in ["A", "B", "C"]},
        )
        c.ok(
            all(
                stability[k]["before"]["memory"] == stability[k]["after"]["memory"]
                and stability[k]["before"]["programs"]
                == stability[k]["after"]["programs"]
                and stability[k]["before"]["materials"]
                == stability[k]["after"]["materials"]
                and stability[k]["before"]["textures"]
                == stability[k]["after"]["textures"]
                and stability[k]["before"]["meshes"] == stability[k]["after"]["meshes"]
                and stability[k]["before"]["totalTris"]
                == stability[k]["after"]["totalTris"]
                for k in ["A", "B", "C"]
            ),
            "PERF-10.16: bounded resources — geometries/textures/programs/materials/meshes stable after repeated cycles",
            {
                k: (stability[k]["before"], stability[k]["after"])
                for k in ["A", "B", "C"]
            },
        )
        c.ok(
            all(stability[k]["idle"] <= 1 for k in ["A", "B", "C"]),
            "PERF-10.17: settled idle Orbit renders ~0 frames in all variants",
            {k: stability[k]["idle"] for k in ["A", "B", "C"]},
        )

        # 18. zero unexpected console/page errors
        all_errs = [(q, e, ce) for q, e, ce in err_log if e or ce]
        c.ok(
            not all_errs,
            "PERF-10.18: zero unexpected console/page errors across all variant runs",
            all_errs[:4],
        )

        # 19. plate + sRGB diagnostics + 20. variant A rollback / read-once
        diag = {}
        for label, query, exp_var in [
            ("plateA_floor", "?batch=floor&plate=A", "floor"),
            ("srgb_off_zone", "?batch=zone&srgb=off", "zone"),
        ]:
            ctx, page, errors, cerr = open_variant(b, query)
            sc = page.evaluate(SCENE_JS)
            diag[label] = {
                "variant": sc["batchInfo"]["variant"],
                "plate": sc["plateInfo"],
                "srgb": sc["srgb"],
                "errors": errors,
                "cerr": cerr,
            }
            ctx.close()
        c.ok(
            diag["plateA_floor"]["variant"] == "floor"
            and diag["plateA_floor"]["plate"]["variant"] == "A"
            and abs(diag["plateA_floor"]["plate"]["orbitOpacity"] - 0.92) < 1e-6
            and diag["plateA_floor"]["plate"]["orbitTransparent"] is True
            and diag["srgb_off_zone"]["variant"] == "zone"
            and diag["srgb_off_zone"]["srgb"] is False
            and not diag["plateA_floor"]["errors"]
            and not diag["srgb_off_zone"]["errors"],
            "PERF-10.19: ?plate=A and ?srgb=off diagnostics remain functional alongside ?batch",
            diag,
        )

        # missing/empty parameter -> default B; unknown -> conservative A;
        # read-once after init (history changes do not re-parse at runtime)
        ctx, page, errors, cerr = open_variant(b, "?batch=unknown")
        v_unknown = page.evaluate("() => window.__mawar.batchInfo.variant")
        page.evaluate("() => history.replaceState(null, '', '?batch=floor')")
        page.wait_for_timeout(150)
        v_after_url_change = page.evaluate("() => window.__mawar.batchInfo.variant")
        sc_unknown = page.evaluate(SCENE_JS)
        ctx.close()
        ctx2, page2, errors2, cerr2 = open_variant(b, "?batch=")
        v_empty = page2.evaluate("() => window.__mawar.batchInfo.variant")
        page2.evaluate("() => history.replaceState(null, '', '?batch=off')")
        page2.wait_for_timeout(150)
        v_empty_after = page2.evaluate("() => window.__mawar.batchInfo.variant")
        ctx2.close()
        c.ok(
            v_unknown == "off"
            and v_after_url_change == "off"
            and sc_unknown["meshes"] == probes["A"]["scene"]["meshes"]
            and sc_unknown["totalTris"] == probes["A"]["scene"]["totalTris"]
            and sc_unknown["batchInfo"]["mergeCalls"] == 0
            and v_empty == "floor"
            and v_empty_after == "floor"
            and not errors
            and not errors2,
            "PERF-10.20: empty ?batch falls to default B; unknown falls back to conservative A; read once at init",
            (v_unknown, v_after_url_change, v_empty, v_empty_after, errors, errors2),
        )

        for ctx, page in pages.values():
            ctx.close()
        b.close()
    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
