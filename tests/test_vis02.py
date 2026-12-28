"""VIS-02 — architectural materials, world-scale UVs, sRGB, display content
and the controlled orbit floor-opacity A/B diagnostic.

Guards the Session 04B feature set:
- VIS-02A/C: per-room finish families (vinyl, carpet, polished porcelain,
  terrazzo, technical floor, timber) with deterministic seeded procedural
  textures generated once; world-scale floor UVs per family period;
  mode-aware material state (Orbit type colours vs Walk neutral finishes);
  cached material state correct across all floors and mode cycles.
- VIS-02B: Orbit walls keep the accepted white/blue look; Walk walls use a
  subtle off-white matte finish; ceiling emissive 0.82, geometry and 21
  luminaires preserved; accent bands/murals preserved.
- VIS-02C/P-8: colour textures are tagged sRGB; no normal/roughness maps or
  new post-processing; no repeated texture generation; stable shader
  programs and bounded resources after warmed mode/floor cycles.
- VIS-02D: procedural display content materials (office, lab, NOC dashboard,
  seminar slide) are shared per variant with emissive maps; CCTV lens keeps
  the dark flat material; matte bezels.
- VIS-02E (refined): default Variant B (opaque orbit floor plates, opacity
  1.0, transparent:false) selected by the owner; explicit `?plate=A` retains
  the transparent 0.92 diagnostic and `?plate=B` is equivalent to default;
  both pre-warmed with flat program counts; Orbit hover/selection preserved.
- Walk-mode refinement: automatic room selection still updates Room Details
  and room detection, but Walk floor plate emissiveIntensity stays 0 before
  and after room entry and the floor material colour/texture/roughness/opacity
  remain stable.
"""

from playwright.sync_api import sync_playwright

from helpers import ARGS, URL


def with_param(param):
    """Append a diagnostic query parameter to the configured base URL
    (supports run_all.py --variants where URL already carries ?batch=...)."""
    return URL + ("&" if "?" in URL else "?") + param


PLATES_JS = r"""() => {
  const out = [];
  window.__mawar.scene.traverse((o) => {
    if (!o.isMesh || !o.userData || !o.userData.roomId || !o.material) return;
    const mat = o.material;
    const sk = mat.userData && mat.userData.surfaceKey;
    if (!sk || !String(sk).startsWith('plate')) return;
    const uv = o.geometry.attributes.uv;
    const top = [];
    for (let i = 8; i < 12; i++) top.push([+uv.getX(i).toFixed(4), +uv.getY(i).toFixed(4)]);
    out.push({
      roomId: o.userData.roomId,
      uuid: mat.uuid,
      surfaceKey: sk,
      transparent: mat.transparent,
      opacity: +mat.opacity.toFixed(3),
      color: mat.color.getHexString(),
      mapUuid: mat.map ? mat.map.uuid : null,
      mapCs: mat.map ? mat.map.colorSpace : null,
      mapRepeat: mat.map ? [mat.map.repeat.x, mat.map.repeat.y] : null,
      roughness: +mat.roughness.toFixed(3),
      metalness: +mat.metalness.toFixed(3),
      env: mat.envMapIntensity,
      emissive: mat.emissive.getHexString(),
      emissiveIntensity: +mat.emissiveIntensity.toFixed(3),
      family: o.userData.finishFamily,
      uvPeriod: o.userData.uvPeriod,
      size: o.userData.size,
      top: top,
      sideU: +uv.getX(1).toFixed(4),
      sideV: +uv.getY(1).toFixed(4),
    });
  });
  return out;
}"""

TEX_JS = r"""() => {
  const m = window.__mawar;
  const maps = [];
  let dataMaps = 0;
  m.scene.traverse((o) => {
    if (!o.material) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    mats.forEach((mat) => {
      if (!mat) return;
      ['map', 'emissiveMap'].forEach((s) => {
        const t = mat[s];
        if (t && t.isTexture) {
          maps.push({
            slot: s,
            cs: t.colorSpace,
            uuid: t.uuid,
            w: t.image ? t.image.width : null,
            h: t.image ? t.image.height : null,
          });
        }
      });
      ['normalMap', 'roughnessMap', 'metalnessMap', 'bumpMap', 'aoMap', 'displacementMap'].forEach((s) => {
        if (mat[s]) dataMaps++;
      });
    });
  });
  const bg = m.scene.background;
  const volumes = [];
  m.scene.traverse((o) => {
    if (o.isMesh && o.userData && o.userData.roomId && o.material && o.material.depthWrite === false) {
      volumes.push({ visible: o.visible, opacity: o.material.opacity });
    }
  });
  return {
    maps,
    dataMaps,
    bgNull: bg === null,
    bgCs: bg && bg.isTexture ? bg.colorSpace : null,
    envSet: !!m.scene.environment,
    envMapping: m.scene.environment ? m.scene.environment.mapping : null,
    envInfo: JSON.parse(JSON.stringify(m.envInfo)),
    programs: m.renderer.info.programs ? m.renderer.info.programs.length : null,
    mem: { geo: m.renderer.info.memory.geometries, tex: m.renderer.info.memory.textures },
    volumes,
  };
}"""

CEIL_JS = r"""() => {
  const m = window.__mawar;
  let ceil = null, panels = 0, trims = 0, panelTris = 0, trimTris = 0, key = null;
  const tris = (g) => {
    if (!g) return 0;
    const n = g.index ? g.index.count : (g.attributes.position ? g.attributes.position.count : 0);
    return Math.round(n / 3);
  };
  m.scene.traverse((o) => {
    if (o.isLight && o.castShadow) key = o;
    if (!o.isMesh || !o.material) return;
    const mat = o.material;
    if (mat.emissive && mat.emissive.getHexString() === 'c3d2e6') {
      const p = o.geometry.parameters || {};
      const uv = o.geometry.attributes.uv;
      const top = [];
      for (let i = 8; i < 12; i++) top.push([+uv.getX(i).toFixed(3), +uv.getY(i).toFixed(3)]);
      ceil = {
        ei: mat.emissiveIntensity,
        y: +o.position.y.toFixed(2),
        w: p.width, h: p.height, d: p.depth,
        mapCs: mat.map ? mat.map.colorSpace : null,
        top: top,
      };
    }
    /* PERF-10: in the batched diagnostic variants the 21 panels / 21 trims
       are merged into fewer meshes (1 floor, 4 zone) with identical total
       triangles (21 x 12 = 252). Source counts live in __mawar.batchInfo;
       the default plain URL keeps the original 21 + 21 meshes. */
    if (mat.emissive && mat.emissive.getHexString() === 'fff0d2') { panels++; panelTris += tris(o.geometry); }
    if (mat.color && mat.color.getHexString() === 'c3ccd8') { trims++; trimTris += tris(o.geometry); }
  });
  return {
    ceil: ceil, panels: panels, trims: trims,
    panelTris: panelTris, trimTris: trimTris,
    batchInfo: JSON.parse(JSON.stringify(m.batchInfo)),
    shadow: key ? {
      auto: m.renderer.shadowMap.autoUpdate,
      enabled: m.renderer.shadowMap.enabled,
      left: key.shadow.camera.left, right: key.shadow.camera.right,
      top: key.shadow.camera.top, bottom: key.shadow.camera.bottom,
      map: [key.shadow.mapSize.x, key.shadow.mapSize.y],
    } : null,
  };
}"""

SCREEN_JS = r"""() => {
  const out = [];
  let bezel = null;
  window.__mawar.scene.traverse((o) => {
    if (!o.isMesh || !o.material) return;
    const mat = o.material;
    const key = mat.userData && mat.userData.surfaceKey;
    if (key === 'bezel' && !bezel) {
      bezel = { roughness: +mat.roughness.toFixed(2), metalness: +mat.metalness.toFixed(2), color: mat.color.getHexString() };
    }
    if (!key || !['screenOffice', 'screenLab', 'boardDash', 'boardSlide', 'screen'].includes(key)) return;
    out.push({
      key: key,
      uuid: mat.uuid,
      hasEmissiveMap: !!(mat.emissiveMap && mat.emissiveMap.isTexture),
      mapCs: mat.emissiveMap ? mat.emissiveMap.colorSpace : null,
      img: mat.emissiveMap && mat.emissiveMap.image ? [mat.emissiveMap.image.width, mat.emissiveMap.image.height] : null,
      emissive: mat.emissive ? mat.emissive.getHexString() : null,
      ei: mat.emissiveIntensity,
    });
  });
  return { items: out, bezel: bezel };
}"""

# room -> (family, period, walk tint hex, type colour hex, walk roughness)
EXPECT = {
    "g-open": ("polished", 2.4, "ffffff", "2f9e73", 0.26),
    "g-collab": ("polished", 2.4, "ffffff", "2f9e73", 0.26),
    "g-reception": ("polished", 2.4, "ffffff", "2f9e73", 0.26),
    "g-noc": ("tech", 1.2, "ffffff", "d1495b", 0.48),
    "g-mdf": ("tech", 1.2, "c2c7ce", "d1495b", 0.48),
    "g-stairc": ("terrazzo", 1.6, "ffffff", "6b7a8f", 0.62),
    "g-lab1": ("vinyl", 1.2, "ffffff", "7c5cd6", 0.55),
    "g-lab2": ("vinyl", 1.2, "ffffff", "7c5cd6", 0.55),
    "f-offices": ("carpet", 1.0, "9ea4ad", "2f7fc4", 0.96),
    "f-idf": ("tech", 1.2, "c2c7ce", "d1495b", 0.48),
    "f-stairc": ("terrazzo", 1.6, "ffffff", "6b7a8f", 0.62),
    "f-postgrad": ("vinyl", 1.2, "ffffff", "7c5cd6", 0.55),
    "f-seminar": ("carpet", 1.0, "6e7480", "c98a12", 0.97),
    "f-backstage": ("vinyl", 1.2, "f1f0ec", "c98a12", 0.55),
    "s-ai1": ("vinyl", 1.2, "ffffff", "7c5cd6", 0.55),
    "s-cyber": ("vinyl", 1.2, "ffffff", "7c5cd6", 0.55),
    "s-idf": ("tech", 1.2, "c2c7ce", "d1495b", 0.48),
    "s-stairc": ("terrazzo", 1.6, "ffffff", "6b7a8f", 0.62),
    "s-ai2": ("vinyl", 1.2, "ffffff", "7c5cd6", 0.55),
    "s-multimedia": ("vinyl", 1.2, "ffffff", "7c5cd6", 0.55),
    "t-offices": ("carpet", 1.0, "9ea4ad", "2f7fc4", 0.96),
    "t-idf": ("tech", 1.2, "c2c7ce", "d1495b", 0.48),
    "t-stairc": ("terrazzo", 1.6, "ffffff", "6b7a8f", 0.62),
    "t-net1": ("vinyl", 1.2, "ffffff", "7c5cd6", 0.55),
    "t-net2": ("vinyl", 1.2, "ffffff", "7c5cd6", 0.55),
    "t-conf": ("wood", 1.0, "d8c9b2", "c98a12", 0.55),
}

REQUIRED_TEX = [
    "paver",
    "floor:vinyl",
    "floor:carpet",
    "floor:polished",
    "floor:terrazzo",
    "floor:tech",
    "floor:wood",
    "wall",
    "ceiling",
    "fallback",
    "outdoorGround",
    "mural:0",
    "mural:1",
    "mural:2",
    "mural:3",
    "mural:4",
    "screen:screenOffice",
    "screen:screenLab",
    "screen:boardDash",
    "screen:boardSlide",
]

FLOOR_SCREENS = {
    "ground": {"screenLab", "screenOffice", "boardDash", "screen"},
    "first": {"screenLab", "screenOffice", "boardSlide", "screen"},
    "second": {"screenLab", "screen"},
    "third": {"screenLab", "screenOffice", "screen"},
}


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


def stage_box(page):
    return page.locator("#stage").bounding_box()


def close_to(a, b, eps=1e-3):
    return abs(a - b) <= eps


def check_walk_floor(c, page, floor_id, plates_by_floor):
    plates = page.evaluate(PLATES_JS)
    plates_by_floor[floor_id] = plates
    cur = {p["roomId"]: p for p in plates}
    si = page.evaluate("() => window.__mawar.surfaceInfo")
    expected_ids = [rid for rid in EXPECT if rid in cur]
    ok_map = True
    detail = []
    for rid, p in cur.items():
        fam, period, tint, tcol, rough = EXPECT[rid]
        fam_uuid = si["textureUuids"]["families"].get(fam)
        want_u = p["size"]["w"] / period
        want_v = p["size"]["d"] / period
        cond = (
            p["surfaceKey"] == "plateOpaque"
            and p["transparent"] is False
            and close_to(p["opacity"], 1.0)
            and p["color"] == tint
            and p["mapUuid"] == fam_uuid
            and p["mapCs"] == "srgb"
            and p["mapRepeat"] == [1, 1]
            and close_to(p["roughness"], rough)
            and p["family"] == fam
            and close_to(p["uvPeriod"], period)
            and close_to(p["top"][1][0], want_u, 1e-2)
            and close_to(p["top"][0][1], want_v, 1e-2)
            and close_to(p["top"][1][0] / p["size"]["w"], 1.0 / period, 1e-3)
            and p["emissive"] == "fff4e8"
            and close_to(p["emissiveIntensity"], 0.0)
        )
        if not cond:
            ok_map = False
            detail.append((rid, p, (fam, period, tint, rough, (want_u, want_v))))
    c.ok(
        ok_map,
        "VIS-02A/C: Walk floor materials + world-scale UVs match the mapping table on %s"
        % floor_id,
        detail[:3],
    )
    return cur


def run():
    from helpers import Check

    c = Check("VIS02")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)

        # ================= Default Variant B (owner-selected) =================
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors, console_errors = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console",
            lambda m: console_errors.append(m.text) if m.type == "error" else None,
        )
        page.goto(URL)
        page.wait_for_function(
            "window.__mawar && window.__mawar.renderer", timeout=25000
        )
        page.wait_for_timeout(700)

        c.ok(
            not errors and not console_errors,
            "boot: zero console/page errors",
            (errors, console_errors),
        )

        pi = page.evaluate("() => window.__mawar.plateInfo")
        c.ok(
            pi["variant"] == "B"
            and close_to(pi["orbitOpacity"], 1.0)
            and pi["orbitTransparent"] is False
            and pi["orbitMaterialPath"] == "opaque"
            and pi["defaultVariant"] == "B",
            "VIS-02E: plain URL loads approved default Variant B (opaque, opacity 1.0)",
            pi,
        )

        # ---- texture pre-generation + sRGB metadata ----
        si0 = page.evaluate("() => window.__mawar.surfaceInfo")
        ts = si0["texStats"]
        c.ok(
            all(k in ts and ts[k]["genCount"] == 1 for k in REQUIRED_TEX),
            "VIS-02C: every procedural texture family generated exactly once at init",
            {k: ts.get(k, {}).get("genCount") for k in REQUIRED_TEX},
        )
        c.ok(
            all(ts[k]["colorSpace"] == "srgb" for k in REQUIRED_TEX)
            and si0["srgb"] is True,
            "P-8: every procedural colour texture is tagged sRGB",
            {
                k: ts[k]["colorSpace"]
                for k in REQUIRED_TEX
                if ts[k]["colorSpace"] != "srgb"
            },
        )
        c.ok(
            isinstance(si0["texGenMs"], (int, float)) and si0["texGenMs"] > 0,
            "VIS-02C: procedural texture generation time measured (%.1f ms)"
            % si0["texGenMs"],
            si0["texGenMs"],
        )

        tex = page.evaluate(TEX_JS)
        c.ok(
            all(m["cs"] == "srgb" for m in tex["maps"])
            and tex["bgNull"]
            and tex["envSet"]
            and tex["envInfo"]["generationCount"] == 1,
            "P-8: all scene colour maps sRGB, orbit background null, env untouched",
            (
                [m for m in tex["maps"] if m["cs"] != "srgb"][:3],
                tex["bgNull"],
                tex["envSet"],
            ),
        )
        c.ok(
            tex["dataMaps"] == 0,
            "VIS-02C: no normal/roughness/metalness/bump/AO/displacement maps",
            tex["dataMaps"],
        )
        c.ok(
            len(tex["volumes"]) >= 8 and all(v["visible"] for v in tex["volumes"]),
            "VIS-02C: orbit room volume helpers present and visible",
            len(tex["volumes"]),
        )

        # ---- Orbit material state (approved Variant B default) ----
        orbit_plates = page.evaluate(PLATES_JS)
        orbit_by_room = {x["roomId"]: x for x in orbit_plates}
        ok_orbit = True
        odetail = []
        for rid, pl in orbit_by_room.items():
            fam, period, tint, tcol, rough = EXPECT[rid]
            cond = (
                pl["surfaceKey"] == "plateOpaque"
                and pl["transparent"] is False
                and close_to(pl["opacity"], 1.0)
                and pl["color"] == tcol
                and pl["mapUuid"] == si0["textureUuids"]["paver"]
                and pl["mapCs"] == "srgb"
                and pl["mapRepeat"] == [1, 1]
                and close_to(pl["roughness"], 0.62)
                and pl["family"] == fam
                and close_to(pl["uvPeriod"], 2.4)
                and close_to(pl["top"][1][0], pl["size"]["w"] / 2.4, 1e-2)
                and close_to(pl["top"][0][1], pl["size"]["d"] / 2.4, 1e-2)
                and pl["emissive"] == tcol
                and close_to(pl["emissiveIntensity"], 0.0)
            )
            if not cond:
                ok_orbit = False
                odetail.append((rid, pl))
        c.ok(
            ok_orbit and len(orbit_plates) == 8,
            "VIS-02C/E: default Orbit plates are opaque (opacity 1.0) with type colours + shared paver texture + world-scale UVs",
            odetail[:3],
        )
        uv_extents = {
            (
                round(x["top"][1][0], 3),
                round(x["top"][0][1], 3),
                x["size"]["w"],
                x["size"]["d"],
            )
            for x in orbit_plates
        }
        c.ok(
            len(uv_extents) > 2
            and all(
                close_to(x["top"][1][0] / x["size"]["w"], 1 / 2.4, 1e-3)
                for x in orbit_plates
            ),
            "VIS-02C: differently sized rooms get different orbit UV extents at the same metre scale",
            sorted(uv_extents)[:4],
        )

        c.ok(
            si0["wall"]["color"] == "f2f5fa"
            and close_to(si0["wall"]["roughness"], 0.66)
            and si0["wall"]["map"] == "fallback"
            and si0["wall"]["mapColorSpace"] == "srgb",
            "VIS-02B: Orbit walls keep the accepted white/blue appearance (neutral fallback map)",
            si0["wall"],
        )

        ceil = page.evaluate(CEIL_JS)
        ce = ceil["ceil"]
        cbi = ceil["batchInfo"]
        cvariant = cbi["variant"]
        exp_panel_meshes = 21 if cvariant == "off" else cbi["ceiling"]["panelMeshes"]
        exp_trim_meshes = 21 if cvariant == "off" else cbi["ceiling"]["trimMeshes"]
        c.ok(
            ce
            and close_to(ce["ei"], 0.82)
            and close_to(ce["y"], 2.79, 0.01)
            and close_to(ce["w"], 72.4, 0.05)
            and close_to(ce["h"], 0.18, 0.01)
            and close_to(ce["d"], 37.4, 0.05)
            and cbi["ceiling"]["panels"] == 21
            and cbi["ceiling"]["trims"] == 21
            and ceil["panels"] == exp_panel_meshes
            and ceil["trims"] == exp_trim_meshes
            and ceil["panelTris"] == 252
            and ceil["trimTris"] == 252,
            "VIS-02B/P-11: ceiling 0.82, geometry and 21 luminaires unchanged (source 21/21, tris 252/252, meshes %d/%d)"
            % (ceil["panels"], ceil["trims"]),
            (ce, ceil["panels"], ceil["trims"], ceil["panelTris"], ceil["trimTris"]),
        )
        c.ok(
            ce
            and ce["mapCs"] == "srgb"
            and close_to(ce["top"][1][0], 72.4 / 1.2, 0.05)
            and close_to(ce["top"][0][1], 37.4 / 1.2, 0.05),
            "VIS-02B/C: ceiling texture sRGB + world-scale 0.6 m panel grid UVs",
            ce and ce["top"],
        )
        c.ok(
            ceil["shadow"]
            and ceil["shadow"]["left"] == -41
            and ceil["shadow"]["right"] == 41
            and ceil["shadow"]["top"] == 34.5
            and ceil["shadow"]["bottom"] == -34.5
            and ceil["shadow"]["map"] == [2048, 2048]
            and ceil["shadow"]["auto"] is False,
            "SHADOW-01: 82x69 m shadow bounds + frozen shadow updates preserved",
            ceil["shadow"],
        )

        init_programs = tex["programs"]

        # ---- Orbit hover + selected-room behaviour ----
        page.evaluate("() => document.getElementById('zoomReset').click()")
        page.wait_for_timeout(450)
        pt = label_point(page, "Open Access Computer Lab 1")
        box = stage_box(page)
        hover_ok = False
        if pt:
            page.mouse.move(box["x"] + pt["x"], box["y"] + pt["y"])
            page.wait_for_timeout(300)
            hp = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
            hover_ok = (
                hp["g-lab1"]["emissiveIntensity"] == 0.3
                and close_to(hp["g-lab1"]["opacity"], 1.0)
                and close_to(hp["g-lab2"]["opacity"], 1.0)
                and hp["g-lab2"]["emissiveIntensity"] == 0.0
                and page.evaluate("() => !!document.querySelector('.room-label.hover')")
            )
        c.ok(
            hover_ok,
            "VIS-02E: Orbit hover highlight/emissive behaviour preserved (Variant B default)",
            pt,
        )

        sel_ok = False
        if pt:
            page.mouse.click(box["x"] + pt["x"], box["y"] + pt["y"])
            page.wait_for_timeout(400)
            sp = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
            selected_ok = (
                sp["g-lab1"]["emissiveIntensity"] == 0.55
                and close_to(sp["g-lab1"]["opacity"], 1.0)
                and "Open Access Computer Lab 1"
                in (page.locator("#panelBody .room-name").inner_text())
                and page.evaluate(
                    "() => !!document.querySelector('.room-label.active')"
                )
            )
            page.evaluate("() => document.getElementById('panelClose').click()")
            page.mouse.move(5, 5)
            page.wait_for_timeout(250)
            rp = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
            reset_ok = rp["g-lab1"]["emissiveIntensity"] == 0.0 and close_to(
                rp["g-lab1"]["opacity"], 1.0
            )
            sel_ok = selected_ok and reset_ok
        c.ok(
            sel_ok,
            "VIS-02E: Orbit selected-room panel/highlight and reset preserved (Variant B default)",
            pt,
        )
        page.mouse.move(5, 5)
        page.wait_for_timeout(150)

        # ---- Walk mode: walls, plates, UVs, screens, all floors ----
        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(450)
        si_w = page.evaluate("() => window.__mawar.surfaceInfo")
        c.ok(
            si_w["wall"]["color"] == "ede8dc"
            and close_to(si_w["wall"]["roughness"], 0.85)
            and si_w["wall"]["map"] == "wall"
            and si_w["wall"]["mapColorSpace"] == "srgb",
            "VIS-02B: Walk walls use subtle off-white matte plaster finish",
            si_w["wall"],
        )
        tex_w = page.evaluate(TEX_JS)
        c.ok(
            all(not v["visible"] for v in tex_w["volumes"]),
            "VIS-02C: room volume glass helpers hidden in Walk",
            [v for v in tex_w["volumes"] if v["visible"]][:2],
        )
        c.ok(
            tex_w["bgCs"] == "srgb" and tex_w["envSet"],
            "VIS-01: Walk daylight sky stays sRGB and shared environment unchanged",
            (tex_w["bgCs"], tex_w["envSet"]),
        )

        plates_by_floor = {}
        ground_walk = check_walk_floor(c, page, "ground", plates_by_floor)
        # shared family texture reuse: two labs share the same vinyl texture,
        # vinyl differs from polished/tech; maps not mutated per room
        c.ok(
            ground_walk["g-lab1"]["mapUuid"] == ground_walk["g-lab2"]["mapUuid"]
            and ground_walk["g-lab1"]["mapUuid"]
            != ground_walk["g-reception"]["mapUuid"]
            and ground_walk["g-noc"]["mapUuid"] != ground_walk["g-lab1"]["mapUuid"]
            and ground_walk["g-noc"]["color"] == "ffffff"
            and ground_walk["g-mdf"]["color"] == "c2c7ce",
            "VIS-02A/C: family textures shared + NOC lighter than MDF/IDF",
            (
                ground_walk["g-lab1"]["mapUuid"],
                ground_walk["g-reception"]["mapUuid"],
                ground_walk["g-noc"]["color"],
                ground_walk["g-mdf"]["color"],
            ),
        )
        # Walk refinement: floor emissive intensity is always 0 regardless of
        # automatic room selection (no selection glow / brightness change).
        c.ok(
            all(p["emissive"] == "fff4e8" for p in ground_walk.values())
            and all(p["emissiveIntensity"] == 0.0 for p in ground_walk.values()),
            "VIS-02C/refinement: Walk floor emissive stays 0 (no automatic selection glow)",
            [
                (p["roomId"], p["emissive"], p["emissiveIntensity"])
                for p in ground_walk.values()
            ][:4],
        )

        # screens (ground floor): lab, office(rec), NOC dash, CCTV lens
        sc = page.evaluate(SCREEN_JS)
        by_key = {}
        for it in sc["items"]:
            by_key.setdefault(it["key"], []).append(it)
        g_keys = set(by_key.keys())
        c.ok(
            FLOOR_SCREENS["ground"].issubset(g_keys),
            "VIS-02D: ground displays map to lab/office/dashboard content + dark CCTV lens",
            sorted(g_keys),
        )
        content_ok = True
        for k in ["screenLab", "screenOffice", "boardDash"]:
            items = by_key.get(k, [])
            if not items:
                content_ok = False
                continue
            uuids = {x["uuid"] for x in items}
            if (
                len(uuids) != 1
                or not all(x["hasEmissiveMap"] and x["mapCs"] == "srgb" for x in items)
                or items[0]["emissive"] != "ffffff"
            ):
                content_ok = False
        if "screen" in by_key:
            content_ok = content_ok and all(
                not x["hasEmissiveMap"] for x in by_key["screen"]
            )
        c.ok(
            content_ok,
            "VIS-02D: display materials shared per variant, emissiveMap sRGB, CCTV lens flat",
            {k: len(v) for k, v in by_key.items()},
        )
        c.ok(
            by_key.get("screenLab")
            and by_key["screenLab"][0]["img"] == [256, 144]
            and by_key.get("screenOffice")
            and by_key["screenOffice"][0]["img"] == [256, 144]
            and by_key.get("boardDash")
            and by_key["boardDash"][0]["img"] == [512, 200],
            "VIS-02D: procedural screen content canvas dimensions (lab/office 256x144, NOC 512x200)",
            {k: v[0]["img"] for k, v in by_key.items() if v},
        )
        c.ok(
            sc["bezel"]
            and close_to(sc["bezel"]["roughness"], 0.52, 0.01)
            and close_to(sc["bezel"]["metalness"], 0.05, 0.01),
            "VIS-02D: monitor bezels are matte (roughness 0.52, metalness 0.05)",
            sc["bezel"],
        )

        # visit the remaining floors in walk; map check + screens + cache
        for fid, label_name in [
            ("first", "f-offices"),
            ("second", "s-stairc"),
            ("third", "t-conf"),
        ]:
            page.evaluate("(f) => window.__mawar.selectFloor(f)", fid)
            page.wait_for_timeout(450)
            check_walk_floor(c, page, fid, plates_by_floor)
            scf = page.evaluate(SCREEN_JS)
            keys = {x["key"] for x in scf["items"]}
            c.ok(
                FLOOR_SCREENS[fid].issubset(keys)
                and frozenset(keys) == frozenset(FLOOR_SCREENS[fid]),
                "VIS-02D: %s display material assignments" % fid,
                sorted(keys),
            )
            if fid == "first":
                slide = [x for x in scf["items"] if x["key"] == "boardSlide"]
                c.ok(
                    slide
                    and slide[0]["hasEmissiveMap"]
                    and slide[0]["mapCs"] == "srgb"
                    and slide[0]["img"] == [512, 200]
                    and slide[0]["emissive"] == "ffffff",
                    "VIS-02D: seminar presentation slide uses shared 512x200 emissive material",
                    slide[:1],
                )
                # Walk refinement (owner-reported issue): enter Seminar Room
                # from offices; Room Details must update automatically while
                # the floor material stays stable and emissive stays 0.
                rects = page.evaluate(
                    """() => {
                        const rr = window.__mawar.walk.roomRects;
                        const off = rr.find((r) => r.id === 'f-offices').rect;
                        const sem = rr.find((r) => r.id === 'f-seminar').rect;
                        return { off: off, sem: sem };
                    }"""
                )
                page.evaluate(
                    """(r) => window.__mawar.walk.spawn((r.x1 + r.x2) / 2, (r.z1 + r.z2) / 2, 0, -0.05)""",
                    rects["off"],
                )
                page.wait_for_timeout(350)
                off_panel = page.locator("#panelBody .room-name").inner_text()
                pre_sem = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}[
                    "f-seminar"
                ]
                page.evaluate(
                    """(r) => window.__mawar.walk.spawn((r.x1 + r.x2) / 2, (r.z1 + r.z2) / 2, 0, -0.05)""",
                    rects["sem"],
                )
                page.wait_for_timeout(400)
                sem_panel = page.locator("#panelBody .room-name").inner_text()
                post_plates = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
                post_sem = post_plates["f-seminar"]
                fields = [
                    "uuid",
                    "color",
                    "mapUuid",
                    "mapRepeat",
                    "roughness",
                    "metalness",
                    "opacity",
                    "transparent",
                    "emissive",
                    "emissiveIntensity",
                    "family",
                    "uvPeriod",
                ]
                stable = all(pre_sem[f] == post_sem[f] for f in fields)
                c.ok(
                    "Office" in off_panel
                    and sem_panel == "Seminar Room"
                    and post_sem["emissiveIntensity"] == 0.0
                    and all(
                        p["emissiveIntensity"] == 0.0 for p in post_plates.values()
                    ),
                    "VIS-02 refinement: entering Seminar Room updates Room Details automatically with zero floor emissive",
                    (off_panel, sem_panel, post_sem["emissiveIntensity"]),
                )
                c.ok(
                    stable
                    and post_sem["color"] == "6e7480"
                    and post_sem["transparent"] is False
                    and close_to(post_sem["opacity"], 1.0)
                    and post_sem["mapUuid"]
                    and close_to(post_sem["roughness"], 0.97),
                    "VIS-02 refinement: Seminar Room floor material colour/texture/roughness/opacity stable across selection",
                    (pre_sem, post_sem),
                )

        # all 26 rooms cached; walk state correct
        si_all_walk = page.evaluate("() => window.__mawar.surfaceInfo")
        c.ok(
            si_all_walk["roomMatCount"] == 26
            and len(si_all_walk["plates"]) == 26
            and all(
                pl["family"] == EXPECT[pl["roomId"]][0] for pl in si_all_walk["plates"]
            ),
            "VIS-02A: all 26 room finishes mapped across the four floors",
            (
                si_all_walk["roomMatCount"],
                [
                    pl["roomId"]
                    for pl in si_all_walk["plates"]
                    if pl["roomId"] not in EXPECT
                ],
            ),
        )

        # switch to orbit while on third floor: ALL cached floors must update
        page.evaluate("() => window.__mawar.setMode('orbit')")
        page.wait_for_timeout(350)
        si_all_orbit = page.evaluate("() => window.__mawar.surfaceInfo")
        c.ok(
            all(
                pl["activeSurfaceKey"] == "plateOpaque"
                and pl["activeTransparent"] is False
                and close_to(pl["opacity"], 1.0)
                and pl["uvPeriod"] == 2.4
                and pl["activeMapUuid"] == si_all_orbit["textureUuids"]["paver"]
                and pl["activeColor"] == EXPECT[pl["roomId"]][3]
                and close_to(pl["activeRoughness"], 0.62)
                for pl in si_all_orbit["plates"]
            ),
            "VIS-02C: mode flip updates cached materials on ALL floors (no stale Walk state)",
            [
                pl
                for pl in si_all_orbit["plates"]
                if pl["activeSurfaceKey"] != "plateOpaque"
            ][:2],
        )
        # switch back to walk on third floor: all cached entries neutral
        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(350)
        si_all_walk2 = page.evaluate("() => window.__mawar.surfaceInfo")
        c.ok(
            all(
                pl["activeSurfaceKey"] == "plateOpaque"
                and pl["activeTransparent"] is False
                and close_to(pl["opacity"], 1.0)
                and pl["activeColor"] == EXPECT[pl["roomId"]][2]
                and pl["uvPeriod"] == EXPECT[pl["roomId"]][1]
                and pl["activeMapUuid"]
                == si_all_walk2["textureUuids"]["families"][EXPECT[pl["roomId"]][0]]
                for pl in si_all_walk2["plates"]
            ),
            "VIS-02C: returning to Walk restores neutral cached state on ALL floors",
            [
                pl
                for pl in si_all_walk2["plates"]
                if pl["activeSurfaceKey"] != "plateOpaque"
            ][:2],
        )

        page.evaluate("() => window.__mawar.selectFloor('ground')")
        page.wait_for_timeout(400)
        page.evaluate("() => window.__mawar.setMode('orbit')")
        page.wait_for_timeout(400)

        # ================= program/resource stability + idle =================
        p_warm = page.evaluate("() => window.__mawar.renderer.info.programs.length")
        c.ok(
            p_warm == init_programs,
            "VIS-02C: shader programs already fully warmed at init (%d)"
            % init_programs,
            (init_programs, p_warm),
        )
        tex_before = page.evaluate("() => window.__mawar.surfaceInfo.texStats")
        mem_before = page.evaluate(
            "() => ({ geo: window.__mawar.renderer.info.memory.geometries, tex: window.__mawar.renderer.info.memory.textures, prog: window.__mawar.renderer.info.programs.length })"
        )
        scene_before = page.evaluate(
            """() => {
                const mats = new Set(), texs = new Set();
                window.__mawar.scene.traverse((o) => {
                    if (!o.material) return;
                    (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => {
                        if (!m) return;
                        mats.add(m);
                        ['map', 'emissiveMap'].forEach((s) => { if (m[s] && m[s].isTexture) texs.add(m[s]); });
                    });
                });
                return { mats: mats.size, texs: texs.size, rooms: window.__mawar.surfaceInfo.roomMatCount };
            }"""
        )
        base_plates = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
        lab_orbit_uuid = base_plates["g-lab1"]["uuid"]

        cycles_ok = True
        for _ in range(3):
            page.evaluate("() => window.__mawar.setMode('walk')")
            page.wait_for_timeout(180)
            wp = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
            if (
                wp["g-lab1"]["surfaceKey"] != "plateOpaque"
                or not close_to(wp["g-lab1"]["opacity"], 1.0)
                or wp["g-lab1"]["emissiveIntensity"] != 0.0
                or any(p["emissiveIntensity"] != 0.0 for p in wp.values())
            ):
                cycles_ok = False
            page.evaluate("() => window.__mawar.setMode('orbit')")
            page.wait_for_timeout(180)
            op = {x["roomId"]: x for x in page.evaluate(PLATES_JS)}
            if (
                op["g-lab1"]["uuid"] != lab_orbit_uuid
                or not close_to(op["g-lab1"]["opacity"], 1.0)
                or op["g-lab1"]["emissiveIntensity"] != 0.0
            ):
                cycles_ok = False
        c.ok(
            cycles_ok
            and page.evaluate("() => window.__mawar.renderer.info.programs.length")
            == p_warm,
            "VIS-02C/E: 3 Orbit/Walk cycles stable — pre-warmed opaque plates, Walk emissive 0, flat programs",
            p_warm,
        )

        # 20 orbit floor switches + 12 walk floor switches
        floors = ["first", "second", "third", "ground"]
        switch_ok = True
        for i in range(20):
            fid = floors[i % 4]
            r = page.evaluate(
                """(fid) => {
                    const m = window.__mawar;
                    const p0 = m.renderer.info.programs.length;
                    m.selectFloor(fid);
                    return { p0: p0, p1: m.renderer.info.programs.length, mode: m.mode() };
                }""",
                fid,
            )
            if r["p0"] != p_warm or r["p1"] != p_warm:
                switch_ok = False
            page.wait_for_timeout(80)
        switch_ok = (
            switch_ok
            and page.evaluate("() => window.__mawar.renderer.info.programs.length")
            == p_warm
        )
        c.ok(
            switch_ok,
            "VIS-02C: shader programs flat across 20 Orbit floor switches",
            p_warm,
        )

        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(250)
        walk_switch_ok = True
        for i in range(12):
            fid = floors[i % 4]
            r = page.evaluate(
                """(fid) => {
                    const m = window.__mawar;
                    const p0 = m.renderer.info.programs.length;
                    m.selectFloor(fid);
                    return { p0: p0, p1: m.renderer.info.programs.length };
                }""",
                fid,
            )
            if r["p0"] != p_warm or r["p1"] != p_warm:
                walk_switch_ok = False
            page.wait_for_timeout(80)
        c.ok(
            walk_switch_ok
            and page.evaluate("() => window.__mawar.renderer.info.programs.length")
            == p_warm,
            "VIS-02C: shader programs flat across 12 Walk floor switches",
            p_warm,
        )
        page.evaluate("() => window.__mawar.setMode('orbit')")
        page.wait_for_timeout(250)
        page.evaluate("() => window.__mawar.selectFloor('ground')")
        page.wait_for_timeout(450)

        tex_after = page.evaluate("() => window.__mawar.surfaceInfo.texStats")
        c.ok(
            all(tex_after[k]["genCount"] == 1 for k in REQUIRED_TEX)
            and all(
                tex_after[k]["genCount"] == tex_before[k]["genCount"]
                for k in REQUIRED_TEX
            ),
            "VIS-02C: no procedural texture is regenerated on mode/floor switches",
            {
                k: tex_after[k]["genCount"]
                for k in REQUIRED_TEX
                if tex_after[k]["genCount"] != 1
            },
        )
        mem_after = page.evaluate(
            "() => ({ geo: window.__mawar.renderer.info.memory.geometries, tex: window.__mawar.renderer.info.memory.textures, prog: window.__mawar.renderer.info.programs.length })"
        )
        scene_counts = page.evaluate(
            """() => {
                const mats = new Set(), texs = new Set();
                window.__mawar.scene.traverse((o) => {
                    if (!o.material) return;
                    (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => {
                        if (!m) return;
                        mats.add(m);
                        ['map', 'emissiveMap'].forEach((s) => { if (m[s] && m[s].isTexture) texs.add(m[s]); });
                    });
                });
                return { mats: mats.size, texs: texs.size, rooms: window.__mawar.surfaceInfo.roomMatCount };
            }"""
        )
        c.ok(
            mem_before["prog"] == mem_after["prog"]
            and mem_before["tex"] == mem_after["tex"]
            and mem_before["geo"] == mem_after["geo"]
            and scene_before == scene_counts
            and scene_counts["rooms"] == 26,
            "VIS-02C: bounded resources after warmed cycles (GPU textures/geometries/materials/room cache stable)",
            (mem_before, mem_after, scene_before, scene_counts),
        )

        # idle orbit renders ~0; floor switch renders
        page.evaluate(
            """() => {
                const r = window.__mawar.renderer;
                if (r.__vis02Idle) return;
                r.__vis02Idle = true;
                const orig = r.render.bind(r);
                window.__vis02Renders = 0;
                r.render = function (s, c) { window.__vis02Renders++; return orig(s, c); };
            }"""
        )
        page.wait_for_timeout(250)
        page.evaluate("() => { window.__vis02Renders = 0; }")
        page.wait_for_timeout(1200)
        idle = page.evaluate("() => window.__vis02Renders")
        c.ok(idle <= 1, "VIS-02C: settled idle Orbit renders ~0 frames", idle)

        n0 = page.evaluate("() => window.__vis02Renders")
        page.evaluate("() => window.__mawar.selectFloor('first')")
        page.wait_for_timeout(400)
        c.ok(
            page.evaluate("(n) => window.__vis02Renders - n", n0) >= 1,
            "VIS-02C: floor switch still triggers a render (on-demand loop preserved)",
        )
        page.evaluate("() => window.__mawar.selectFloor('ground')")
        page.wait_for_timeout(350)
        page.evaluate("() => document.getElementById('zoomReset').click()")
        page.wait_for_timeout(350)

        c.ok(
            not errors and not console_errors,
            "VIS-02 (default Variant B): zero console/page errors across all cycles",
            (errors, console_errors),
        )
        ctx.close()

        # ================= Explicit diagnostic overrides =================
        # Plain URL loads Variant B (verified above). Explicit ?plate=A must
        # still work for the retained transparent comparison, and ?plate=B
        # remains accepted.
        ctxA = b.new_context(viewport={"width": 1280, "height": 800})
        pa = ctxA.new_page()
        a_errors, a_console = [], []
        pa.on("pageerror", lambda e: a_errors.append(str(e)))
        pa.on(
            "console",
            lambda m: a_console.append(m.text) if m.type == "error" else None,
        )
        pa.goto(with_param("plate=A"))
        pa.wait_for_function("window.__mawar && window.__mawar.renderer", timeout=25000)
        pa.wait_for_timeout(700)
        pia = pa.evaluate("() => window.__mawar.plateInfo")
        a_plates = pa.evaluate(PLATES_JS)
        c.ok(
            pia["variant"] == "A"
            and close_to(pia["orbitOpacity"], 0.92)
            and pia["orbitTransparent"] is True
            and pia["orbitMaterialPath"] == "transparent"
            and pia["defaultVariant"] == "B"
            and len(a_plates) == 8
            and all(
                p["surfaceKey"] == "plateOrbitA"
                and p["transparent"] is True
                and close_to(p["opacity"], 0.92)
                and p["color"] == EXPECT[p["roomId"]][3]
                and p["mapUuid"]
                and close_to(p["roughness"], 0.62)
                for p in a_plates
            ),
            "VIS-02E: explicit ?plate=A override still uses legacy transparent plate path",
            (pia, a_plates[:2]),
        )
        a_programs = pa.evaluate("() => window.__mawar.renderer.info.programs.length")
        c.ok(
            a_programs == init_programs,
            "VIS-02E: explicit Variant A has the same pre-warmed program count (%d)"
            % init_programs,
            a_programs,
        )
        # hover/selection work in explicit Variant A
        pa.evaluate("() => document.getElementById('zoomReset').click()")
        pa.wait_for_timeout(400)
        pta = label_point(pa, "Open Access Computer Lab 1")
        boxa = stage_box(pa)
        a_hover = False
        if pta:
            pa.mouse.move(boxa["x"] + pta["x"], boxa["y"] + pta["y"])
            pa.wait_for_timeout(300)
            ha = {x["roomId"]: x for x in pa.evaluate(PLATES_JS)}
            a_hover = (
                ha["g-lab1"]["emissiveIntensity"] == 0.3
                and close_to(ha["g-lab1"]["opacity"], 1.0)
                and close_to(ha["g-lab2"]["opacity"], 0.92)
                and ha["g-lab2"]["emissiveIntensity"] == 0.0
            )
        c.ok(
            a_hover,
            "VIS-02E: explicit Variant A hover highlight works",
            pta,
        )
        a_sel = False
        if pta:
            pa.mouse.click(boxa["x"] + pta["x"], boxa["y"] + pta["y"])
            pa.wait_for_timeout(400)
            sa = {x["roomId"]: x for x in pa.evaluate(PLATES_JS)}
            picked = (
                sa["g-lab1"]["emissiveIntensity"] == 0.55
                and close_to(sa["g-lab1"]["opacity"], 1.0)
                and "Open Access Computer Lab 1"
                in pa.locator("#panelBody .room-name").inner_text()
            )
            pa.evaluate("() => document.getElementById('panelClose').click()")
            pa.mouse.move(5, 5)
            pa.wait_for_timeout(250)
            ra = {x["roomId"]: x for x in pa.evaluate(PLATES_JS)}
            reset_a = ra["g-lab1"]["emissiveIntensity"] == 0.0 and close_to(
                ra["g-lab1"]["opacity"], 0.92
            )
            a_sel = picked and reset_a
        c.ok(
            a_sel,
            "VIS-02E: explicit Variant A selected-room panel/highlight and reset works",
            pta,
        )
        # A mode/floor cycles: variant stays A, Walk neutral + zero emissive,
        # Orbit returns to transparent plate path, programs flat
        a_cycle_ok = True
        for _ in range(2):
            pa.evaluate("() => window.__mawar.setMode('walk')")
            pa.wait_for_timeout(180)
            wp = {x["roomId"]: x for x in pa.evaluate(PLATES_JS)}
            if (
                pa.evaluate("() => window.__mawar.plateInfo.variant") != "A"
                or wp["g-lab1"]["surfaceKey"] != "plateOpaque"
                or wp["g-lab1"]["transparent"] is not False
                or wp["g-lab1"]["color"] != "ffffff"
                or wp["g-lab1"]["roughness"] != 0.55
                or any(p["emissiveIntensity"] != 0.0 for p in wp.values())
            ):
                a_cycle_ok = False
            pa.evaluate("() => window.__mawar.setMode('orbit')")
            pa.wait_for_timeout(180)
            op = {x["roomId"]: x for x in pa.evaluate(PLATES_JS)}
            if (
                op["g-lab1"]["surfaceKey"] != "plateOrbitA"
                or op["g-lab1"]["transparent"] is not True
                or not close_to(op["g-lab1"]["opacity"], 0.92)
                or op["g-lab1"]["color"] != EXPECT["g-lab1"][3]
            ):
                a_cycle_ok = False
        c.ok(
            a_cycle_ok
            and pa.evaluate("() => window.__mawar.renderer.info.programs.length")
            == a_programs,
            "VIS-02E: explicit Variant A stays A, Walk neutral/emissive 0, Orbit transparent, programs flat",
        )
        pa.evaluate("() => window.__mawar.selectFloor('first')")
        pa.wait_for_timeout(300)
        c.ok(
            pa.evaluate("() => window.__mawar.renderer.info.programs.length")
            == a_programs,
            "VIS-02E: explicit Variant A flat across floor switch",
        )
        # explicit ?plate=B still resolves to opaque Variant B
        pa.goto(with_param("plate=B"))
        pa.wait_for_function("window.__mawar && window.__mawar.renderer", timeout=25000)
        pa.wait_for_timeout(600)
        pib = pa.evaluate("() => window.__mawar.plateInfo")
        b_plates = pa.evaluate(PLATES_JS)
        c.ok(
            pib["variant"] == "B"
            and close_to(pib["orbitOpacity"], 1.0)
            and pib["orbitTransparent"] is False
            and all(
                p["surfaceKey"] == "plateOpaque"
                and p["transparent"] is False
                and close_to(p["opacity"], 1.0)
                for p in b_plates
            ),
            "VIS-02E: explicit ?plate=B override resolves to opaque Variant B",
            (pib, b_plates[:2]),
        )
        c.ok(
            not a_errors and not a_console,
            "VIS-02 (explicit overrides): zero console/page errors",
            (a_errors, a_console),
        )
        ctxA.close()

        # ================= P-8 / sRGB diagnostic isolation =================
        ctxS = b.new_context(viewport={"width": 1280, "height": 800})
        ps = ctxS.new_page()
        s_errors = []
        ps.on("pageerror", lambda e: s_errors.append(str(e)))
        ps.goto(with_param("srgb=off"))
        ps.wait_for_function("window.__mawar && window.__mawar.renderer", timeout=25000)
        ps.wait_for_timeout(600)
        sis = ps.evaluate("() => window.__mawar.surfaceInfo")
        c.ok(
            sis["srgb"] is False
            and all(st["colorSpace"] == "" for st in sis["texStats"].values())
            and not s_errors,
            "P-8 diagnostic: ?srgb=off disables colour-texture tagging for isolated comparison",
            (
                sis["srgb"],
                [k for k, v in sis["texStats"].items() if v["colorSpace"] != ""][:3],
                s_errors,
            ),
        )
        ctxS.close()
        b.close()
    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
