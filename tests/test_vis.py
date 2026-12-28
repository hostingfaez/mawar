"""VIS-01 + SHADOW-01 — neutral environment lighting, daylight sky and
shadow-camera coverage regression checks.

Guards the Session 04A feature set:
- VIS-01: one neutral RoomEnvironment PMREM shared by Orbit and Walk on the
  eligible hardware path; one-time generation at init; environment texture
  never regenerated or un-set across mode/floor switches; balanced lights;
  restrained per-material envMapIntensity; ceiling emissive 0.82 (P-11);
  natural daylight walk background, clean orbit background; warm-up keeps
  shader programs flat across mode cycles and floor switches; idle rendering
  preserved.
- P-7 lightweight adaptive path: confirmed software renderers (real
  SwiftShader context) and unavailable renderer identification skip PMREM
  conservatively and keep the readable no-environment lighting levels; the
  genuine WebGL failure fallback (test_aud02_fallback) stays intact.
- SHADOW-01: measured 82x69 m shadow ortho covers the full building
  footprint + slab + 2 m shadow ring in light space; 2048 map, bias and
  normalBias retained; autoUpdate stays false and invalidation still works.
"""

import os

from playwright.sync_api import sync_playwright

from helpers import ARGS, ARGS_NOGL, GL_COUNTER, URL

SW_ARGS = [
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
]

# deterministic simulated "renderer identification unavailable" branch
NO_DEBUG_INFO = """(() => {
  const patch = (P) => {
    if (!P) return;
    const orig = P.prototype.getExtension;
    P.prototype.getExtension = function (name) {
      if (name === 'WEBGL_debug_renderer_info') return null;
      return orig.apply(this, arguments);
    };
  };
  patch(window.WebGLRenderingContext);
  patch(window.WebGL2RenderingContext);
  return true;
})()"""

SCENE_CHECK = r"""() => {
  const m = window.__mawar;
  const lights = [];
  let standardCount = 0, envMin = Infinity, envMax = -Infinity, envMissing = 0;
  let wall = null, plate = null, slab = null, ceiling = null, panel = null, trim = null;
  let skylines = 0, groundPlane = null;
  const mats = new Set();
  m.scene.traverse((o) => {
    if (o.isLight) lights.push({ type: o.type, intensity: o.intensity, castShadow: !!o.castShadow });
    if (!o.isMesh || !o.material) return;
    const mat = o.material;
    if (mat.isMeshStandardMaterial) {
      standardCount++;
      const e = mat.envMapIntensity;
      if (typeof e !== 'number') envMissing++;
      else { envMin = Math.min(envMin, e); envMax = Math.max(envMax, e); }
      mats.add(mat);
      const hex = mat.color ? mat.color.getHexString() : '';
      if (hex === 'f2f5fa' && mat.side === 2) wall = { env: e, roughness: mat.roughness };
      if (hex === 'd7dde6' && mat.map) slab = { env: e };
      if (mat.emissive && mat.emissive.getHexString() === 'c3d2e6') ceiling = {
        emissive: mat.emissiveIntensity,
        env: e,
        y: +o.position.y.toFixed(2),
        w: o.geometry && o.geometry.parameters ? +o.geometry.parameters.width.toFixed(2) : null,
        h: o.geometry && o.geometry.parameters ? +o.geometry.parameters.height.toFixed(2) : null,
        d: o.geometry && o.geometry.parameters ? +o.geometry.parameters.depth.toFixed(2) : null,
      };
      if (mat.emissive && mat.emissive.getHexString() === 'fff0d2') panel = { env: e, emissive: mat.emissiveIntensity };
      if (hex === 'c3ccd8') trim = { env: e };
      const sk = mat.userData && mat.userData.surfaceKey;
      if (sk === 'plateOpaque' || sk === 'plateOrbitA') {
        plate = { env: e, opacity: +mat.opacity.toFixed(2), transparent: mat.transparent, surfaceKey: sk };
      }
    }
    if (mat.isMeshBasicMaterial && mat.color && mat.color.getHexString() === '8794a6') skylines++;
    if (o.geometry && o.geometry.type === 'PlaneGeometry' && o.geometry.parameters && o.geometry.parameters.width === 620) {
      groundPlane = { w: o.geometry.parameters.width, h: o.geometry.parameters.height };
    }
  });
  const furn = {};
  mats.forEach((mat) => {
    const hex = mat.color ? mat.color.getHexString() : '';
    if (['93a2b8', '161f2f', '0a0f18', 'dfe7f2', '0b1524', '9fd4ee', '0a1524', '2f7fe0'].includes(hex)) {
      furn[hex] = { env: mat.envMapIntensity, metalness: mat.metalness };
    }
  });
  return {
    envInfo: m.envInfo,
    envSet: !!m.scene.environment,
    envIsTexture: !!(m.scene.environment && m.scene.environment.isTexture),
    envMapping: m.scene.environment ? m.scene.environment.mapping : null,
    envUuid: m.scene.environment ? m.scene.environment.uuid : null,
    bgNull: m.scene.background === null,
    bgIsTexture: !!(m.scene.background && m.scene.background.isTexture),
    lights,
    lightCount: lights.length,
    standardCount,
    envMin: envMin === Infinity ? null : envMin,
    envMax: envMax === -Infinity ? null : envMax,
    envMissing,
    wall, plate, slab, ceiling, panel, trim, furn,
    skylines, groundPlane,
    batchInfo: m.batchInfo ? JSON.parse(JSON.stringify(m.batchInfo)) : null,
    programs: m.renderer.info.programs ? m.renderer.info.programs.length : null,
  };
}"""

SKY_CHECK = r"""() => {
  const bg = window.__mawar.scene.background;
  if (!bg || !bg.image) return null;
  const c = bg.image;
  const g = c.getContext('2d');
  const pts = [
    ['zenith', 0.5, 0.04], ['upper', 0.5, 0.22], ['mid', 0.5, 0.36],
    ['horizon_l', 0.25, 0.5], ['horizon_c', 0.5, 0.5], ['horizon_r', 0.75, 0.5],
    ['below', 0.5, 0.65], ['sun', 0.68, 0.2],
  ];
  const out = { size: [c.width, c.height], mapping: bg.mapping, samples: {} };
  pts.forEach(([name, fx, fy]) => {
    const d = g.getImageData(Math.floor(fx * c.width), Math.floor(fy * c.height), 1, 1).data;
    out.samples[name] = [d[0], d[1], d[2]];
  });
  return out;
}"""

SHADOW_CHECK = r"""async () => {
  const THREE = await import('/vendor/three.module.js');
  const m = window.__mawar;
  let key = null;
  m.scene.traverse((o) => { if (o.isDirectionalLight && o.castShadow) key = o; });
  if (!key) return null;
  const sh = key.shadow;
  sh.updateMatrices(key);
  const cam = sh.camera;
  cam.updateProjectionMatrix();
  const inv = new THREE.Matrix4().copy(cam.matrixWorldInverse);
  // building footprint (70×35, height 0..2.7), slab (72.4×37.4, -0.5..0.3)
  // and a 2 m ground ring around the slab (-0.5..0) — the measured scope
  const boxes = [
    [-35, 35, -17.5, 17.5, 0, 2.7],
    [-36.2, 36.2, -18.7, 18.7, -0.5, 0.3],
    [-38.2, 38.2, -20.7, 20.7, -0.5, 0],
  ];
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  const v = new THREE.Vector3();
  for (const [x1, x2, z1, z2, y0, y1] of boxes) {
    for (const x of [x1, x2]) for (const z of [z1, z2]) for (const y of [y0, y1]) {
      v.set(x, y, z).applyMatrix4(inv);
      minX = Math.min(minX, v.x); maxX = Math.max(maxX, v.x);
      minY = Math.min(minY, v.y); maxY = Math.max(maxY, v.y);
    }
  }
  return {
    left: cam.left, right: cam.right, top: cam.top, bottom: cam.bottom,
    width: cam.right - cam.left, height: cam.top - cam.bottom,
    near: cam.near, far: cam.far,
    mapSize: [sh.mapSize.x, sh.mapSize.y],
    bias: sh.bias, normalBias: sh.normalBias,
    needed: { minX, maxX, minY, maxY },
    margin: {
      left: +(minX - cam.left).toFixed(2), right: +(cam.right - maxX).toFixed(2),
      bottom: +(minY - cam.bottom).toFixed(2), top: +(cam.top - maxY).toFixed(2),
    },
    autoUpdate: m.renderer.shadowMap.autoUpdate,
    enabled: m.renderer.shadowMap.enabled,
  };
}"""


def run():
    from helpers import Check

    c = Check("VIS")
    with sync_playwright() as p:
        # ---------- 1. hardware-eligible path: env, lights, sky, ceiling ----------
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors, reqs = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: reqs.append(r.url))
        page.add_init_script(GL_COUNTER)
        page.goto(URL)
        page.wait_for_function(
            "window.__mawar && window.__mawar.renderer", timeout=25000
        )
        page.wait_for_timeout(700)

        c.ok(not errors, "boot: zero console/page errors", errors)
        c.ok(
            not [u for u in reqs if "http" in u and "127.0.0.1" not in u],
            "VIS-01: no external runtime assets/HDRI/textures requested",
            [u for u in reqs if "127.0.0.1" not in u][:4],
        )

        # walk.js invariant
        walk_src = open(
            os.path.join(os.path.dirname(os.path.dirname(__file__)), "js", "walk.js"),
            encoding="utf-8",
        ).read()
        c.ok(
            'from "three"' not in walk_src
            and "from 'three'" not in walk_src
            and "three.module" not in walk_src,
            "js/walk.js stays free of three.js imports",
        )

        sc = page.evaluate(SCENE_CHECK)
        info = sc["envInfo"]
        eligible_real = bool(info["eligible"] and info["generated"])
        if eligible_real:
            c.ok(
                sc["envSet"] and sc["envIsTexture"] and sc["envMapping"] == 306,
                "VIS-01: neutral PMREM environment is set as a CubeUV texture",
                (sc["envSet"], sc["envIsTexture"], sc["envMapping"]),
            )
            c.ok(
                info["backend"] == "room-environment"
                and info["generationCount"] == 1
                and info["pmremRuns"] == 1
                and info["lighting"] == "env",
                "VIS-01: RoomEnvironment PMREM generated exactly once at init",
                info,
            )
            c.ok(
                info["environmentUuid"] == info["textureUuid"] == sc["envUuid"],
                "VIS-01: environment texture identity recorded",
                (info["environmentUuid"], sc["envUuid"]),
            )
            c.ok(
                isinstance(info["initMs"], (int, float)) and info["initMs"] > 0,
                "VIS-01: PMREM initialization cost measured (%.1f ms)" % info["initMs"],
                info["initMs"],
            )
            c.ok(
                abs(sc["lights"][0]["intensity"] - 0.55) < 0.001
                and abs(sc["lights"][1]["intensity"] - 0.10) < 0.001
                and abs(sc["lights"][2]["intensity"] - 1.35) < 0.001,
                "VIS-01: env-path light rebalance applied (hemi 0.55, ambient 0.10, key 1.35)",
                sc["lights"],
            )
        else:
            # hardware unavailable on this machine (e.g. software-only host):
            # exercise the eligible branch deterministically with a simulated
            # renderer string, clearly not a hardware benchmark
            ctx2 = b.new_context(viewport={"width": 1280, "height": 800})
            p2 = ctx2.new_page()
            p2.add_init_script(
                """(() => {
                  const patch = (P) => {
                    if (!P) return;
                    const orig = P.prototype.getParameter;
                    P.prototype.getParameter = function (p) {
                      if (p === 37446) return 'ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)';
                      if (p === 7937) return 'Google Inc. (NVIDIA)';
                      return orig.apply(this, arguments);
                    };
                  };
                  patch(window.WebGLRenderingContext);
                  patch(window.WebGL2RenderingContext);
                })()"""
            )
            p2.goto(URL)
            p2.wait_for_function(
                "window.__mawar && window.__mawar.renderer", timeout=25000
            )
            p2.wait_for_timeout(600)
            sc2 = p2.evaluate(SCENE_CHECK)
            i2 = sc2["envInfo"]
            c.ok(
                sc2["envSet"]
                and sc2["envIsTexture"]
                and i2["generated"]
                and i2["generationCount"] == 1
                and i2["lighting"] == "env",
                "VIS-01: eligible path (simulated renderer id) generates PMREM once",
                i2,
            )
            ctx2.close()

        c.ok(sc["bgNull"], "VIS-01: Orbit background stays clean/null")
        c.ok(
            sc["lightCount"] == 6
            and abs(sc["lights"][3]["intensity"] - 0.5) < 0.001
            and abs(sc["lights"][4]["intensity"] - 0.28) < 0.001
            and abs(sc["lights"][5]["intensity"] - 0.0) < 0.001,
            "VIS-01: light count fixed at 6; orbit walkLight off",
            sc["lights"],
        )

        # ceiling emissive 0.82 (P-11) + unchanged ceiling geometry
        ce = sc["ceiling"]
        c.ok(
            ce and abs(ce["emissive"] - 0.82) < 0.001,
            "P-11: ceiling slab emissiveIntensity is 0.82 (was 0.92)",
            ce,
        )
        c.ok(
            ce
            and abs(ce["y"] - 2.79) < 0.01
            and abs(ce["w"] - 72.4) < 0.05
            and abs(ce["h"] - 0.18) < 0.01
            and abs(ce["d"] - 37.4) < 0.05,
            "P-11: ceiling slab placement/dimensions unchanged",
            ce,
        )
        c.ok(
            sc["panel"] and abs(sc["panel"]["emissive"] - 1.15) < 0.001,
            "P-11: recessed light panels unchanged",
            sc["panel"],
        )

        # envMapIntensity applied, restrained
        c.ok(
            sc["envMissing"] == 0
            and sc["envMin"] > 0
            and sc["envMax"] <= 1.1
            and sc["standardCount"] > 10,
            "VIS-01: every MeshStandardMaterial has a restrained envMapIntensity",
            (sc["envMissing"], sc["envMin"], sc["envMax"], sc["standardCount"]),
        )
        c.ok(
            sc["wall"] and abs(sc["wall"]["env"] - 0.55) < 0.001,
            "VIS-01: wall envMapIntensity 0.55",
            sc["wall"],
        )
        # VIS-02 refinement (owner-selected Variant B): the default Orbit
        # floor plate is now the opaque path at opacity 1.0. This directly
        # supersedes the Session 04A "opacity 0.92 preserved" expectation;
        # envMapIntensity 0.35 coverage is preserved/strengthened.
        c.ok(
            sc["plate"]
            and abs(sc["plate"]["env"] - 0.35) < 0.001
            and sc["plate"]["surfaceKey"] == "plateOpaque"
            and sc["plate"]["transparent"] is False
            and abs(sc["plate"]["opacity"] - 1.0) < 0.001,
            "VIS-01/VIS-02B: room plate envMapIntensity 0.35 with opaque Variant B default (opacity 1.0)",
            sc["plate"],
        )
        c.ok(
            sc["slab"] and abs(sc["slab"]["env"] - 0.4) < 0.001,
            "VIS-01: slab envMapIntensity 0.4",
            sc["slab"],
        )
        c.ok(
            ce
            and abs(ce["env"] - 0.3) < 0.001
            and sc["trim"]
            and abs(sc["trim"]["env"] - 0.3) < 0.001,
            "VIS-01: ceiling/trim envMapIntensity 0.3",
            (ce, sc["trim"]),
        )
        f = sc["furn"] or {}
        c.ok(
            f.get("93a2b8", {}).get("env") == 1.1
            and f.get("161f2f", {}).get("env") == 1.0
            and f.get("dfe7f2", {}).get("env") == 0.3
            and f.get("0b1524", {}).get("env") == 0.4
            and f.get("9fd4ee", {}).get("env") == 1.0
            and f.get("0a1524", {}).get("env") == 0.4,
            "VIS-01: furniture per-material envMapIntensity applied",
            f,
        )
        # PERF-10: the batched diagnostic variants merge the 26 skyline
        # source blocks into 1 (floor) or 8 (zone) meshes with identical
        # total geometry (26 x 12 = 312 tris); source count is tracked in
        # batchInfo. The default plain URL keeps the 26 separate meshes.
        sbi = sc.get("batchInfo") or {}
        svariant = sbi.get("variant", "off")
        expected_skyline_meshes = (
            26 if svariant == "off" else sbi["outdoor"]["skylineMeshes"]
        )
        c.ok(
            sc["skylines"] == expected_skyline_meshes
            and sbi.get("outdoor", {}).get("skylineBlocks") == 26
            and sc["groundPlane"]
            and sc["groundPlane"]["w"] == 620
            and sc["groundPlane"]["h"] == 620,
            "VIS-01: exterior environment geometry preserved (26 skyline source blocks -> %d meshes + 620 m ground)"
            % sc["skylines"],
            (sc["skylines"], svariant, sc["groundPlane"]),
        )

        # walk sky/background + env identity preserved
        env_uuid0 = sc["envUuid"]
        gen0 = (info["generationCount"], info["pmremRuns"])
        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(350)
        sw = page.evaluate(SCENE_CHECK)
        sky = page.evaluate(SKY_CHECK)
        c.ok(
            sw["bgIsTexture"]
            and sky
            and sky["size"] == [1024, 512]
            and sky["mapping"] == 303,
            "VIS-01: Walk shows a procedural equirect sky background (1024×512)",
            (sw["bgIsTexture"], sky and sky["size"], sky and sky["mapping"]),
        )
        if sky:
            z = sky["samples"]["zenith"]
            h = sky["samples"]["horizon_c"]
            c.ok(
                z[2] > z[0] and max(z) - min(z) < 120,
                "VIS-01: daylight zenith is soft natural blue (not indigo/saturated)",
                z,
            )
            c.ok(
                min(h) > 170 and abs(h[0] - h[2]) < 30,
                "VIS-01: horizon is pale neutral daylight (not sunset orange/purple)",
                h,
            )
            no_orange = all(s[0] - s[2] <= 35 for s in sky["samples"].values())
            not_dark = all(min(s) >= 80 for s in sky["samples"].values())
            c.ok(
                no_orange and not_dark,
                "VIS-01: no sunset orange/purple or dark-indigo sky bands",
                sky["samples"],
            )
        c.ok(
            sw["envUuid"] == env_uuid0
            and sw["envInfo"]["generationCount"] == gen0[0]
            and sw["envInfo"]["pmremRuns"] == gen0[1]
            and sw["lightCount"] == 6
            and abs(sw["lights"][5]["intensity"] - 1.9) < 0.001,
            "VIS-01: Walk keeps the same environment texture; walkLight 1.9; 6 lights",
            (sw["envUuid"], env_uuid0, sw["lights"][5]["intensity"]),
        )
        c.ok(
            abs(sw["ceiling"]["emissive"] - 0.82) < 0.001 and sw["envSet"],
            "P-11/VIS-01: ceiling 0.82 and env remain in Walk mode",
            sw["ceiling"],
        )

        # ---------- 2. three complete Orbit/Walk cycles: programs/env stable ----------
        page.evaluate("() => window.__mawar.setMode('orbit')")
        page.wait_for_timeout(300)
        p0 = page.evaluate("() => window.__mawar.renderer.info.programs.length")
        cycles = []
        for _ in range(3):
            page.evaluate("() => window.__mawar.setMode('walk')")
            page.wait_for_timeout(220)
            pw = page.evaluate(
                "() => ({ p: window.__mawar.renderer.info.programs.length, u: window.__mawar.envInfo.environmentUuid, g: window.__mawar.envInfo.generationCount, r: window.__mawar.envInfo.pmremRuns, bg: !!window.__mawar.scene.background, n: (() => { let n=0; window.__mawar.scene.traverse(o=>{if(o.isLight)n++}); return n; })() })"
            )
            page.evaluate("() => window.__mawar.setMode('orbit')")
            page.wait_for_timeout(220)
            po = page.evaluate(
                "() => ({ p: window.__mawar.renderer.info.programs.length, u: window.__mawar.envInfo.environmentUuid, g: window.__mawar.envInfo.generationCount, r: window.__mawar.envInfo.pmremRuns, bg: window.__mawar.scene.background === null, n: (() => { let n=0; window.__mawar.scene.traverse(o=>{if(o.isLight)n++}); return n; })() })"
            )
            cycles.append((pw, po))
        c.ok(
            all(x[0]["p"] == p0 and x[1]["p"] == p0 for x in cycles),
            "VIS-01: shader programs flat across 3 complete Orbit/Walk cycles (start %d)"
            % p0,
            [[x[0]["p"], x[1]["p"]] for x in cycles],
        )
        c.ok(
            all(
                x[0]["u"] == env_uuid0
                and x[1]["u"] == env_uuid0
                and x[0]["g"] == gen0[0]
                and x[1]["g"] == gen0[0]
                and x[0]["r"] == gen0[1]
                and x[1]["r"] == gen0[1]
                for x in cycles
            ),
            "VIS-01: environment texture not regenerated across mode cycles",
            [(x[0]["g"], x[1]["g"]) for x in cycles],
        )
        c.ok(
            all(
                x[0]["bg"] and x[1]["bg"] and x[0]["n"] == 6 and x[1]["n"] == 6
                for x in cycles
            ),
            "VIS-01: walk background / orbit clean background and light count preserved",
            [[x[0]["bg"], x[1]["bg"], x[0]["n"]] for x in cycles],
        )

        # ---------- 3. 20 floor switches: programs/env/shadow invalidation ----------
        page.evaluate(
            """() => {
                const r = window.__mawar.renderer;
                if (r.__visWrapped) return;
                r.__visWrapped = true;
                window.__visFrames = [];
                const orig = r.render.bind(r);
                r.render = function (s, c) {
                    const g0 = window.__glcount ? window.__glcount.calls : 0;
                    const t0 = performance.now();
                    const n = orig(s, c);
                    window.__visFrames.push({ gl: window.__glcount ? window.__glcount.calls - g0 : 0, dur: performance.now() - t0 });
                    return n;
                };
            }"""
        )
        page.evaluate("() => window.__mawar.selectFloor('ground')")
        page.wait_for_timeout(400)
        prog_before = page.evaluate(
            "() => window.__mawar.renderer.info.programs.length"
        )
        switches = []
        for i in range(20):
            fid = ["first", "second", "third", "ground"][i % 4]
            row = page.evaluate(
                """(f) => {
                    const m = window.__mawar;
                    const p0 = m.renderer.info.programs.length;
                    const u0 = m.envInfo.environmentUuid;
                    const g0 = m.envInfo.generationCount;
                    m.selectFloor(f);
                    return { f, p0, u0, g0 };
                }""",
                fid,
            )
            page.wait_for_timeout(90)
            row2 = page.evaluate(
                "() => ({ p: window.__mawar.renderer.info.programs.length, u: window.__mawar.envInfo.environmentUuid, g: window.__mawar.envInfo.generationCount, r: window.__mawar.envInfo.pmremRuns })"
            )
            switches.append(
                (row["p0"], row2["p"], row2["u"], row2["g"], row2["r"], row["u0"])
            )
        prog_after = page.evaluate("() => window.__mawar.renderer.info.programs.length")
        c.ok(
            prog_after == prog_before
            and all(s[0] == s[1] == prog_before for s in switches),
            "VIS-01: shader programs flat across 20 floor switches (start %d)"
            % prog_before,
            (prog_before, prog_after),
        )
        c.ok(
            all(
                s[2] == env_uuid0
                and s[5] == env_uuid0
                and s[3] == gen0[0]
                and s[4] == gen0[1]
                for s in switches
            ),
            "VIS-01: environment not un-set or regenerated across 20 floor switches",
            (env_uuid0, [s[2] for s in switches[:4]]),
        )

        # shadow invalidation still operates: first post-switch frame has the
        # shadow pass, later frames skip it; autoUpdate stays false
        page.evaluate(
            "() => { window.__visFrames.length = 0; window.__mawar.selectFloor('first'); }"
        )
        page.wait_for_timeout(450)
        page.evaluate("() => document.getElementById('autoRotate').click()")
        page.wait_for_timeout(450)
        page.evaluate("() => document.getElementById('autoRotate').click()")
        page.wait_for_timeout(250)
        frames = page.evaluate(
            "() => window.__visFrames.map((f) => ({ gl: f.gl, dur: +f.dur.toFixed(1) }))"
        )
        gls = [f["gl"] for f in frames]
        # PERF-10 documented update: merged wall casters reduce the shadow
        # pass draw count in the batched diagnostic variants, so assert the
        # shadow spike relative to steady main-pass frames (equivalent
        # lifecycle coverage, no fixed 240-draw assumption).
        steady_floor = min(gls[1:]) if len(gls) > 1 else 0
        c.ok(
            len(gls) >= 2
            and gls[0] >= steady_floor + 30
            and all(g < gls[0] - 20 for g in gls[1:]),
            "SHADOW-01: invalidation still renders the shadow pass once per floor switch",
            gls[:8],
        )
        shadow_state = page.evaluate(
            "() => ({ auto: window.__mawar.renderer.shadowMap.autoUpdate, needs: window.__mawar.renderer.shadowMap.needsUpdate, enabled: window.__mawar.renderer.shadowMap.enabled, type: window.__mawar.renderer.shadowMap.type })"
        )
        c.ok(
            shadow_state["auto"] is False
            and shadow_state["needs"] is False
            and shadow_state["enabled"],
            "SHADOW-01: shadowMap.autoUpdate stays false; needsUpdate consumed",
            shadow_state,
        )

        # mode switch also invalidates once (first walk frame includes shadow pass)
        page.evaluate("() => { window.__mawar.selectFloor('ground'); }")
        page.wait_for_timeout(400)
        page.evaluate(
            "() => { window.__visFrames.length = 0; window.__mawar.setMode('walk'); }"
        )
        page.wait_for_timeout(250)
        wf = page.evaluate("() => window.__visFrames.slice(0, 12).map((f) => f.gl)")
        # PERF-10 documented update: lower content-frame filter (batched
        # variants have steady walk main-pass draw counts below the old 80
        # threshold) and assert the shadow spike as a delta over steady.
        real_walk = [g for g in wf if g >= 20]
        steady_walk = min(real_walk[1:]) if len(real_walk) > 1 else 0
        c.ok(
            len(real_walk) >= 2 and real_walk[0] >= steady_walk + 30,
            "SHADOW-01: mode switch still invalidates the frozen shadow map",
            wf[:8],
        )
        page.evaluate("() => window.__mawar.setMode('orbit')")
        page.wait_for_timeout(400)

        # ---------- 4. shadow-camera coverage measurement (SHADOW-01) ----------
        sh = page.evaluate(SHADOW_CHECK)
        c.ok(
            sh is not None
            and sh["width"] == 82
            and sh["height"] == 69
            and sh["width"] < 116
            and sh["height"] < 116,
            "SHADOW-01: measured smallest safe shadow ortho 82x69 m (was 116x116)",
            sh and (sh["width"], sh["height"]),
        )
        if sh:
            mrg = sh["margin"]
            c.ok(
                min(mrg.values()) >= 1.0,
                "SHADOW-01: light-space bounds cover footprint + slab + 2 m ring with margin",
                mrg,
            )
            c.ok(
                sh["mapSize"] == [2048, 2048]
                and abs(sh["bias"] + 0.0007) < 1e-9
                and abs(sh["normalBias"] - 0.022) < 1e-9
                and sh["near"] == 1
                and sh["far"] == 260
                and sh["autoUpdate"] is False,
                "SHADOW-01: 2048 map, bias/normalBias and frozen lifecycle retained",
                sh,
            )

        # ---------- 5. idle rendering preserved ----------
        page.evaluate(
            """() => {
                const r = window.__mawar.renderer;
                if (r.__visIdle) return;
                r.__visIdle = true;
                window.__visIdleN = 0;
                const orig = r.render.bind(r);
                r.render = function (s, c) { window.__visIdleN++; return orig(s, c); };
            }"""
        )
        page.wait_for_timeout(300)
        page.evaluate("() => { window.__visIdleN = 0; }")
        page.wait_for_timeout(1500)
        idle = page.evaluate("() => window.__visIdleN")
        c.ok(idle <= 1, "VIS-01: settled idle orbit renders ~0 frames", idle)

        c.ok(not errors, "VIS-01: zero console/page errors across the run", errors)
        ctx.close()

        # ---------- 6. real software renderer (SwiftShader): skip PMREM ----------
        bsw = p.chromium.launch(channel="chrome", headless=True, args=SW_ARGS)
        ctx = bsw.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        sw_errors = []
        page.on("pageerror", lambda e: sw_errors.append(str(e)))
        page.goto(URL)
        page.wait_for_function(
            "window.__mawar && window.__mawar.renderer", timeout=45000
        )
        page.wait_for_timeout(700)
        sw = page.evaluate(SCENE_CHECK)
        si = sw["envInfo"]
        c.ok(
            si["software"] is True
            and si["eligible"] is False
            and si["reason"] == "software renderer"
            and "swiftshader" in (si["rendererName"] or "").lower(),
            "P-7: real SwiftShader renderer identified as software",
            (si["reason"], si["rendererName"]),
        )
        c.ok(
            si["generated"] is False
            and si["pmremRuns"] == 0
            and si["generationCount"] == 0
            and not sw["envSet"]
            and si["backend"] == "none"
            and si["lighting"] == "no-env",
            "P-7: software renderer skips PMREM environment generation",
            si,
        )
        c.ok(
            abs(sw["lights"][0]["intensity"] - 0.85) < 0.001
            and abs(sw["lights"][1]["intensity"] - 0.18) < 0.001
            and abs(sw["lights"][2]["intensity"] - 1.35) < 0.001
            and sw["lightCount"] == 6,
            "P-7: no-environment path keeps baseline readable lighting levels",
            sw["lights"],
        )
        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(500)
        sw_walk = page.evaluate(SCENE_CHECK)
        c.ok(
            sw_walk["bgIsTexture"]
            and sw_walk["envSet"] is False
            and abs(sw_walk["lights"][5]["intensity"] - 2.1) < 0.001
            and abs(sw_walk["ceiling"]["emissive"] - 0.82) < 0.001
            and sw_walk["envInfo"]["pmremRuns"] == 0,
            "P-7: software path remains functional (walk, sky, ceiling 0.82, no env)",
            (
                sw_walk["bgIsTexture"],
                sw_walk["lights"][5]["intensity"],
                sw_walk["ceiling"],
            ),
        )
        c.ok(
            not sw_errors
            and page.evaluate("() => !document.querySelector('.stage-fallback')"),
            "P-7: software path still renders WebGL 3D (no forced 2D fallback) with zero errors",
            sw_errors,
        )
        ctx.close()
        bsw.close()

        # ---------- 7. unavailable renderer identification (simulated) ----------
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        page.add_init_script(NO_DEBUG_INFO)
        un_errors = []
        page.on("pageerror", lambda e: un_errors.append(str(e)))
        page.goto(URL)
        page.wait_for_function(
            "window.__mawar && window.__mawar.renderer", timeout=25000
        )
        page.wait_for_timeout(600)
        un = page.evaluate(SCENE_CHECK)
        ui = un["envInfo"]
        c.ok(
            ui["eligible"] is False
            and ui["generated"] is False
            and ui["pmremRuns"] == 0
            and not un["envSet"]
            and ui["lighting"] == "no-env"
            and "unavailable" in ui["reason"],
            "P-7: unavailable renderer identification skips PMREM conservatively (simulated)",
            ui,
        )
        c.ok(
            abs(un["lights"][0]["intensity"] - 0.85) < 0.001
            and abs(un["lights"][1]["intensity"] - 0.18) < 0.001
            and not un_errors,
            "P-7: unknown-identification path stays functional with baseline lighting",
            (un["lights"][:2], un_errors),
        )
        ctx.close()
        b.close()

        # ---------- 8. genuine WebGL failure fallback still works ----------
        bn = p.chromium.launch(channel="chrome", headless=True, args=ARGS_NOGL)
        ctx = bn.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        n_errors = []
        page.on("pageerror", lambda e: n_errors.append(str(e)))
        page.goto(URL)
        page.wait_for_selector(".stage-fallback", timeout=15000)
        msg = page.evaluate("() => document.querySelector('.stage-fallback').innerText")
        c.ok(
            "3D view unavailable" in msg and not n_errors,
            "Genuine WebGL failure fallback remains functional",
            (msg[:80], n_errors),
        )
        ctx.close()
        bn.close()

    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
