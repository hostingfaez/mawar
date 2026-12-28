"""FURN chair-orientation + round-table seating regression checks.

Guards the chair defect reported at Ground Floor -> Main Entrance & Reception
(the round waiting-area table with three chairs):
- taskChair() component placement vs THREE.BufferGeometry.rotateY sign
  convention at 0, 90, 120, 180, 240 and 270 degrees (positions, dimensions,
  orientation, seat/backrest/cushion/armrest/post/base/caster consistency).
- roundTable(faceOut=false) chairs truly face the table centre; faceOut=true
  faces outward; shared round-table callsites (reception 3 chairs, lobby 4,
  collab/common 5).
- Reception waiting-area geometry (3 chairs inward, aligned, same centres).
- Existing workstation monitor/chair orientation at 0 and PI preserved.
- Furniture collider alignment + navigation clearance around the waiting
  table; identical corrected furniture/scene metrics across A/B/C batching
  variants; no increase in draw calls, triangles, textures or shader programs.
"""

from playwright.sync_api import sync_playwright

from helpers import ARGS, URL

BASE = URL.split("?")[0]


def open_variant(b, query):
    ctx = b.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + query)
    page.wait_for_function("window.__mawar && window.__mawar.renderer", timeout=30000)
    page.wait_for_timeout(700)
    return ctx, page, errors


UNIT_JS = r"""async () => {
  const THREE = await import('/vendor/three.module.js');
  const f = await import('/js/furniture.js');
  function fakeBuilder() {
    const calls = { box: [], cyl: [] };
    return {
      calls,
      box(k, w, h, d, x, y, z, ry, solid) {
        calls.box.push({ k, w, h, d, x, y, z, ry: ry || 0, solid: solid !== false });
      },
      cyl(k, rt, rb, h, x, y, z, seg) {
        calls.cyl.push({ k, rt, rb, h, x, y, z, seg });
      },
      sph(k, r, x, y, z) {
        if (!calls.sph) calls.sph = [];
        calls.sph.push({ k, r, x, y, z });
      },
      build() { return new THREE.Group(); },
      colliders() { return []; },
    };
  }
  const wrap = (a) => {
    let v = a % (2 * Math.PI);
    if (v > Math.PI) v -= 2 * Math.PI;
    if (v < -Math.PI) v += 2 * Math.PI;
    return v;
  };
  const angDiff = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));
  // taskChair local components (index order matches taskChair() p() calls)
  const CHAIR_LOCAL = [
    ['chair', 0.48, 0.09, 0.47, 0, 0.465, 0],
    ['cushion', 0.44, 0.06, 0.43, 0, 0.535, 0],
    ['chair', 0.46, 0.56, 0.08, 0, 0.8, 0.215],
    ['cushion', 0.42, 0.48, 0.05, 0, 0.8, 0.165],
    ['metal', 0.035, 0.055, 0.32, -0.252, 0.685, 0.03],
    ['metal', 0.035, 0.055, 0.32, 0.252, 0.685, 0.03],
    ['metal', 0.035, 0.14, 0.035, -0.252, 0.6, -0.11],
    ['metal', 0.035, 0.14, 0.035, 0.252, 0.6, -0.11],
    ['metal', 0.035, 0.14, 0.035, -0.252, 0.6, 0.17],
    ['metal', 0.035, 0.14, 0.035, 0.252, 0.6, 0.17],
    ['metal', 0.09, 0.36, 0.09, 0, 0.27, 0.02],
    ['metal', 0.3, 0.05, 0.09, 0, 0.06, 0.02],
    ['metal', 0.09, 0.05, 0.3, 0, 0.06, 0.02],
    ['rubber', 0.09, 0.08, 0.09, 0, 0.04, 0.19],
    ['rubber', 0.09, 0.08, 0.09, 0, 0.04, -0.15],
    ['rubber', 0.09, 0.08, 0.09, 0.17, 0.04, 0.02],
    ['rubber', 0.09, 0.08, 0.09, -0.17, 0.04, 0.02],
  ];
  const KEY_SEQ = 'chair,cushion,chair,cushion,metal,metal,metal,metal,metal,metal,metal,metal,metal,rubber,rubber,rubber,rubber';

  const chairAngles = [0, 90, 120, 180, 240, 270].map((deg) => {
    const a = (deg * Math.PI) / 180;
    const B = fakeBuilder();
    const cx = 2.5, cz = -1.5;
    f.taskChair(B, cx, cz, a);
    const boxes = B.calls.box;
    let centerErr = 0, orientErr = 0, dimsOk = boxes.length === CHAIR_LOCAL.length, keys = [];
    for (let i = 0; i < Math.min(boxes.length, CHAIR_LOCAL.length); i++) {
      const e = CHAIR_LOCAL[i], c = boxes[i];
      const ex = cx + e[4] * Math.cos(a) - e[6] * Math.sin(a);
      const ez = cz + e[4] * Math.sin(a) + e[6] * Math.cos(a);
      centerErr = Math.max(centerErr, Math.hypot(c.x - ex, c.z - ez));
      orientErr = Math.max(orientErr, Math.abs(angDiff(c.ry, -a)));
      if (
        c.k !== e[0] ||
        Math.abs(c.w - e[1]) > 1e-9 ||
        Math.abs(c.h - e[2]) > 1e-9 ||
        Math.abs(c.d - e[3]) > 1e-9 ||
        Math.abs(c.y - e[5]) > 1e-9
      ) dimsOk = false;
      keys.push(c.k);
    }
    const seat = boxes[0], back = boxes[2], bcush = boxes[3], padL = boxes[4], padR = boxes[5];
    const px = back.x - seat.x, pz = back.z - seat.z;
    const pl = Math.hypot(px, pz) || 1;
    const bx = Math.sin(back.ry), bz = Math.cos(back.ry);
    const axisErr = Math.acos(Math.max(-1, Math.min(1, Math.abs((px * bx + pz * bz) / pl)))) * 180 / Math.PI;
    const backDist = pl;
    const cushionDist = Math.hypot(bcush.x - seat.x, bcush.z - seat.z);
    const padVec = [padR.x - padL.x, padR.z - padL.z];
    const padLen = Math.hypot(padVec[0], padVec[1]) || 1;
    const sideX = Math.cos(padL.ry), sideZ = -Math.sin(padL.ry);
    const sideDot = Math.abs((padVec[0] * sideX + padVec[1] * sideZ) / padLen);
    // real builder build: 4 material bins, 17 boxes x 12 tris = 204 tris
    const rb = f.createBuilder({ collide: true });
    f.taskChair(rb, cx, cz, a);
    const grp = rb.build();
    let tris = 0, meshCount = 0, finite = true;
    const matKeys = [];
    grp.children.forEach((m) => {
      meshCount++;
      matKeys.push(m.material.userData.surfaceKey);
      const g = m.geometry;
      const n = g.index ? g.index.count : (g.attributes.position ? g.attributes.position.count : 0);
      tris += n / 3;
      const pos = g.attributes.position;
      for (let i = 0; i < pos.array.length; i++) if (!isFinite(pos.array[i])) finite = false;
      if (!g.boundingSphere) g.computeBoundingSphere();
      if (!g.boundingSphere || !isFinite(g.boundingSphere.radius) || g.boundingSphere.radius <= 0) finite = false;
    });
    const colliders = rb.colliders();
    let colliderAligned = false;
    if (colliders.length === 1) {
      const col = colliders[0];
      const cw = 0.46 * Math.abs(Math.cos(a)) + 0.08 * Math.abs(Math.sin(a));
      const cd = 0.46 * Math.abs(Math.sin(a)) + 0.08 * Math.abs(Math.cos(a));
      colliderAligned =
        Math.abs((col.x1 + col.x2) / 2 - back.x) < 1e-6 &&
        Math.abs((col.z1 + col.z2) / 2 - back.z) < 1e-6 &&
        Math.abs((col.x2 - col.x1) - cw) < 1e-5 &&
        Math.abs((col.z2 - col.z1) - cd) < 1e-5;
    }
    return {
      deg, count: boxes.length, centerErr, orientErr, dimsOk,
      keysOk: keys.join(',') === KEY_SEQ,
      axisErr: +axisErr.toFixed(5), backDist: +backDist.toFixed(6),
      cushionDist: +cushionDist.toFixed(6), sideDot: +sideDot.toFixed(6),
      finite, meshCount, tris, matKeys: matKeys.sort().join(','),
      colliderCount: colliders.length, colliderAligned,
    };
  });

  function rtCheck(r, n, faceOut) {
    const B = fakeBuilder();
    const cx = -1.2, cz = 4.4;
    f.roundTable(B, cx, cz, r, n, faceOut);
    const boxes = B.calls.box;
    const seats = boxes.filter((c) => c.k === 'chair' && Math.abs(c.h - 0.09) < 1e-6);
    const backs = boxes.filter((c) => c.k === 'chair' && Math.abs(c.h - 0.56) < 1e-6);
    const cushions = boxes.filter((c) => c.k === 'cushion');
    const pads = boxes.filter((c) => c.k === 'metal' && Math.abs(c.w - 0.035) < 1e-6 && Math.abs(c.h - 0.055) < 1e-6 && Math.abs(c.d - 0.32) < 1e-6);
    const posts = boxes.filter((c) => c.k === 'metal' && Math.abs(c.w - 0.035) < 1e-6 && Math.abs(c.h - 0.14) < 1e-6);
    const casts = boxes.filter((c) => c.k === 'rubber');
    const d = r + 0.58;
    let maxAxis = 0, minFacing = 1, maxRadiusErr = 0, missingCenters = 0;
    for (const seat of seats) {
      const back = backs.reduce((best, b) => Math.hypot(b.x - seat.x, b.z - seat.z) < Math.hypot(best.x - seat.x, best.z - seat.z) ? b : best, backs[0]);
      const px = back.x - seat.x, pz = back.z - seat.z;
      const pl = Math.hypot(px, pz) || 1;
      const bx = Math.sin(back.ry), bz = Math.cos(back.ry);
      maxAxis = Math.max(maxAxis, Math.acos(Math.max(-1, Math.min(1, Math.abs((px * bx + pz * bz) / pl)))) * 180 / Math.PI);
      const rx = seat.x - cx, rz = seat.z - cz, rl = Math.hypot(rx, rz) || 1;
      const radDot = (px / pl) * (rx / rl) + (pz / pl) * (rz / rl);
      minFacing = Math.min(minFacing, faceOut ? -radDot : radDot);
      maxRadiusErr = Math.max(maxRadiusErr, Math.abs(rl - d));
    }
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * Math.PI * 2;
      const ex = cx + Math.cos(ang) * d, ez = cz + Math.sin(ang) * d;
      if (!seats.some((s) => Math.hypot(s.x - ex, s.z - ez) < 1e-6)) missingCenters++;
    }
    return {
      n, faceOut, seats: seats.length, backs: backs.length, cushions: cushions.length,
      rubber: casts.length, pads: pads.length, posts: posts.length,
      maxAxisErr: +maxAxis.toFixed(6), minFacingDot: +minFacing.toFixed(6),
      maxRadiusErr: +maxRadiusErr.toExponential(2), missingCenters,
    };
  }
  const roundTables = [
    { name: 'reception', ...rtCheck(0.6, 3, false) },
    { name: 'lobby', ...rtCheck(0.62, 4, false) },
    { name: 'collab', ...rtCheck(0.68, 5, false) },
    { name: 'faceOut', ...rtCheck(0.6, 3, true) },
  ];

  // Reception room furnishing geometry (same rect/data as Ground reception)
  const m = window.__mawar;
  m.selectFloor('ground');
  const rect = m.walk.roomRects.find((r) => r.id === 'g-reception').rect;
  const RB = fakeBuilder();
  f.furnishRoom(RB, { id: 'g-reception', name: 'Reception', furn: { kind: 'reception' } }, rect, []);
  const tx = rect.x2 - 3.4, tz = rect.z2 - 3.6;
  const cushions = RB.calls.box.filter((c) => c.k === 'cushion' && Math.hypot(c.x - tx, c.z - tz) < 2.2);
  const backs = RB.calls.box.filter((c) => c.k === 'chair' && c.h > 0.5 && Math.hypot(c.x - tx, c.z - tz) < 2.2);
  const seatCushions = cushions.filter((c) => Math.abs(c.y - 0.535) < 0.01);
  const backCushions = cushions.filter((c) => Math.abs(c.y - 0.8) < 0.01);
  const receptionChairs = [];
  for (const seat of seatCushions) {
    const bc = backCushions.find((b) => Math.hypot(b.x - seat.x, b.z - seat.z) < 0.3);
    const br = backs.find((b) => Math.hypot(b.x - seat.x, b.z - seat.z) < 0.35);
    if (!bc || !br) continue;
    const px = br.x - seat.x, pz = br.z - seat.z;
    const pl = Math.hypot(px, pz) || 1;
    const rx = seat.x - tx, rz = seat.z - tz;
    const rl = Math.hypot(rx, rz) || 1;
    const bx = Math.sin(br.ry), bz = Math.cos(br.ry);
    const axisErr = Math.acos(Math.max(-1, Math.min(1, Math.abs((px * bx + pz * bz) / pl)))) * 180 / Math.PI;
    receptionChairs.push({
      seat: [+seat.x.toFixed(3), +seat.z.toFixed(3)],
      radius: +rl.toFixed(4),
      radialDot: +(((px / pl) * (rx / rl) + (pz / pl) * (rz / rl))).toFixed(5),
      axisErr: +axisErr.toFixed(5),
      backCushionDist: +Math.hypot(bc.x - seat.x, bc.z - seat.z).toFixed(4),
    });
  }
  const expectedSeats = [0, 1, 2].map((i) => {
    const ang = (i / 3) * Math.PI * 2;
    return [+(tx + Math.cos(ang) * 1.18).toFixed(3), +(tz + Math.sin(ang) * 1.18).toFixed(3)];
  });
  const receptionCentersOk =
    receptionChairs.length === 3 &&
    expectedSeats.every((es) => receptionChairs.some((c) => Math.hypot(c.seat[0] - es[0], c.seat[1] - es[1]) < 0.002));

  function wsCheck(a) {
    const B = fakeBuilder();
    const cx = 3, cz = -2;
    f.workstation(B, cx, cz, a, 'screenLab');
    const boxes = B.calls.box;
    const seat = boxes.find((c) => c.k === 'chair' && Math.abs(c.h - 0.09) < 1e-6);
    const back = boxes.find((c) => c.k === 'chair' && Math.abs(c.h - 0.56) < 1e-6);
    const screen = boxes.find((c) => c.k === 'screenLab');
    const v1 = [back.x - seat.x, back.z - seat.z];
    const v2 = [screen.x - seat.x, screen.z - seat.z];
    const dot = (v1[0] * v2[0] + v1[1] * v2[1]) / ((Math.hypot(v1[0], v1[1]) * Math.hypot(v2[0], v2[1])) || 1);
    const ex = cx - 0.72 * Math.sin(a), ez = cz + 0.72 * Math.cos(a);
    const bx = Math.sin(back.ry), bz = Math.cos(back.ry);
    const axisErr = Math.acos(Math.max(-1, Math.min(1, Math.abs((v1[0] * bx + v1[1] * bz) / Math.hypot(v1[0], v1[1]))))) * 180 / Math.PI;
    const exS = cx - (-0.212) * Math.sin(a);
    const ezS = cz + (-0.212) * Math.cos(a);
    return {
      deg: Math.round((a * 180) / Math.PI),
      seatAtExpected: Math.hypot(seat.x - ex, seat.z - ez) < 1e-6,
      screenAtExpected: Math.hypot(screen.x - exS, screen.z - ezS) < 1e-6,
      chairFacesMonitorDot: +dot.toFixed(5),
      axisErr: +axisErr.toFixed(5),
      screenRyErr: +Math.abs(angDiff(screen.ry, -a)).toExponential(2),
      count: boxes.length,
    };
  }
  const workstations = [wsCheck(0), wsCheck(Math.PI)];
  return {
    chairAngles, roundTables, receptionChairs, receptionCentersOk,
    table: [+tx.toFixed(3), +tz.toFixed(3)], workstations,
  };
}"""

LIVE_JS = r"""() => {
  const m = window.__mawar, s = m.scene, r = m.renderer;
  m.selectFloor('ground');
  m.setMode('orbit');
  s.updateMatrixWorld(true);
  const rect = m.walk.roomRects.find((x) => x.id === 'g-reception').rect;
  const tx = rect.x2 - 3.4, tz = rect.z2 - 3.6;
  const mats = new Set(), texs = new Set();
  let meshes = 0, wallMeshes = 0, invalidBS = 0, fcFalse = 0;
  const furn = { chair: { n: 0, tris: 0, sum: [0, 0, 0] }, cushion: { n: 0, tris: 0, sum: [0, 0, 0] }, rubber: { n: 0, tris: 0, sum: [0, 0, 0] } };
  s.traverse((o) => {
    if (!o.isMesh) return;
    meshes++;
    if (o.frustumCulled === false) fcFalse++;
    if (o.material) {
      const list = Array.isArray(o.material) ? o.material : [o.material];
      list.forEach((mat) => {
        if (!mat) return;
        mats.add(mat);
        ['map', 'emissiveMap'].forEach((sl) => { if (mat[sl] && mat[sl].isTexture) texs.add(mat[sl]); });
      });
      const hex = o.material.color ? o.material.color.getHexString() : '';
      if (hex === 'f2f5fa' || hex === 'ede8dc') wallMeshes++;
      const key = o.material.userData && o.material.userData.surfaceKey;
      if (furn[key] && o.geometry && o.geometry.attributes.position) {
        const g = o.geometry;
        const n = g.index ? g.index.count : g.attributes.position.count;
        furn[key].tris += n / 3;
        const pos = g.attributes.position;
        furn[key].n += pos.count;
        for (let i = 0; i < pos.count; i++) {
          furn[key].sum[0] += pos.getX(i);
          furn[key].sum[1] += pos.getY(i);
          furn[key].sum[2] += pos.getZ(i);
        }
      }
    }
    if (!o.geometry) return;
    if (!o.geometry.boundingSphere) o.geometry.computeBoundingSphere();
    const bs = o.geometry.boundingSphere;
    if (!bs || !isFinite(bs.radius) || bs.radius <= 0) invalidBS++;
  });
  r.render(s, m.camera); r.render(s, m.camera); r.render(s, m.camera);
  const ring = [];
  for (let i = 0; i < 8; i++) {
    const ang = (i / 8) * Math.PI * 2;
    const x = tx + Math.cos(ang) * 0.95, z = tz + Math.sin(ang) * 0.95;
    const res = m.walk._resolve(x, z);
    ring.push(+Math.hypot(res[0] - x, res[1] - z).toFixed(4));
  }
  return {
    draws: r.info.render.calls, renderTris: r.info.render.triangles,
    meshes, wallMeshes, invalidBS, fcFalse,
    programs: r.info.programs ? r.info.programs.length : null,
    memory: { geometries: r.info.memory.geometries, textures: r.info.memory.textures },
    materials: mats.size, tags: Array.from(texs).length,
    sceneTextures: new Set(Array.from(texs)).size,
    colliders: m.walk.count,
    receptionRingMoves: ring,
    furniture: furn,
    table: [+tx.toFixed(3), +tz.toFixed(3)],
  };
}"""


def run():
    from helpers import Check

    c = Check("CHAIRS")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx, page, errors = open_variant(b, "?batch=off")
        unit = page.evaluate(UNIT_JS)

        # 1. taskChair component alignment at 0/90/120/180/240/270 degrees
        ok_angles = True
        angle_detail = []
        for row in unit["chairAngles"]:
            cond = (
                row["count"] == 17
                and row["dimsOk"]
                and row["keysOk"]
                and row["centerErr"] < 1e-9
                and row["orientErr"] < 1e-9
                and row["axisErr"] < 1e-4
                and abs(row["backDist"] - 0.215) < 1e-6
                and abs(row["cushionDist"] - 0.165) < 1e-6
                and row["sideDot"] > 0.999999
                and row["finite"]
                and row["meshCount"] == 4
                and row["tris"] == 204
                and row["matKeys"] == "chair,cushion,metal,rubber"
                and row["colliderCount"] == 1
                and row["colliderAligned"]
            )
            if not cond:
                ok_angles = False
                angle_detail.append(row)
        c.ok(
            ok_angles and len(unit["chairAngles"]) == 6,
            "FURN: chair components aligned at 0/90/120/180/240/270° (seat/backrest/armrests/base/casters, collider aligned)",
            angle_detail[:2],
        )

        # 2. round tables: inward/outward facing + shared callsites
        rt_ok = True
        rt_detail = []
        for row in unit["roundTables"]:
            n = row["n"]
            cond = (
                row["seats"] == n
                and row["backs"] == n
                and row["cushions"] == 2 * n
                and row["rubber"] == 4 * n
                and row["pads"] == 2 * n
                and row["posts"] == 4 * n
                and row["maxAxisErr"] < 1e-4
                and row["minFacingDot"] > 0.999999
                and row["maxRadiusErr"] < 1e-8
                and row["missingCenters"] == 0
            )
            if not cond:
                rt_ok = False
                rt_detail.append(row)
        c.ok(
            rt_ok,
            "FURN: round-table chairs face the table centre (faceOut=false) / outward (true) at reception, lobby and collab callsites",
            rt_detail,
        )

        # 3. reception waiting-area geometry: 3 inward-facing, aligned chairs, unchanged centres
        rec = unit["receptionChairs"]
        c.ok(
            unit["receptionCentersOk"]
            and len(rec) == 3
            and all(
                x["axisErr"] < 1e-4
                and x["radialDot"] > 0.999
                and abs(x["backCushionDist"] - 0.165) < 1e-3
                for x in rec
            ),
            "FURN: reception waiting-area three chairs face the table with aligned components and preserved centres",
            rec,
        )

        # 4. existing workstation orientation at 0 and PI preserved
        ws = unit["workstations"]
        c.ok(
            len(ws) == 2
            and all(
                x["seatAtExpected"]
                and x["screenAtExpected"]
                and x["chairFacesMonitorDot"] < -0.999
                and x["axisErr"] < 1e-4
                and x["screenRyErr"] < 1e-9
                for x in ws
            ),
            "FURN: existing workstation chair faces its monitor at 0° and 180° (orientation preserved)",
            ws,
        )
        ctx.close()

        # 5. live scene A/B/C: identical corrected furniture, bounds, no resource increase
        live = {}
        live_errors = {}
        for label, query in [
            ("A", "?batch=off"),
            ("B", "?batch=floor"),
            ("C", "?batch=zone"),
        ]:
            ctx, page, errs = open_variant(b, query)
            live[label] = page.evaluate(LIVE_JS)
            live_errors[label] = errs
            ctx.close()
        exp = {
            "A": (253, 313, 66, 262),
            "B": (188, 183, 1, 194),
            "C": (197, 205, 10, 212),
        }
        no_increase = True
        detail = {}
        for k, (draws, meshes, walls, geoms) in exp.items():
            v = live[k]
            detail[k] = {
                "draws": v["draws"],
                "meshes": v["meshes"],
                "wallMeshes": v["wallMeshes"],
                "programs": v["programs"],
                "memory": v["memory"],
                "materials": v["materials"],
                "sceneTextures": v["sceneTextures"],
                "colliders": v["colliders"],
                "ring": v["receptionRingMoves"],
            }
            if not (
                v["draws"] == draws
                and v["renderTris"] == 47412
                and v["meshes"] == meshes
                and v["wallMeshes"] == walls
                and v["programs"] == 14
                and v["memory"]["geometries"] == geoms
                and v["memory"]["textures"] == 15
                and v["materials"] == 59
                and v["sceneTextures"] == 10
                and v["invalidBS"] == 0
                and v["fcFalse"] == 0
                and v["colliders"] == 344
                and all(mv == 0 for mv in v["receptionRingMoves"])
                and not live_errors[k]
            ):
                no_increase = False
        c.ok(
            no_increase,
            "FURN: no draw-call/triangle/texture/program increase; valid bounds; collider clearance ring around table free",
            detail,
        )

        def furn_sig(v):
            return {
                k: {
                    "n": v["furniture"][k]["n"],
                    "tris": v["furniture"][k]["tris"],
                    "sum": [round(x, 4) for x in v["furniture"][k]["sum"]],
                }
                for k in ["chair", "cushion", "rubber"]
            }

        c.ok(
            furn_sig(live["A"]) == furn_sig(live["B"]) == furn_sig(live["C"])
            and live["A"]["furniture"]["chair"]["tris"] > 0
            and live["A"]["colliders"]
            == live["B"]["colliders"]
            == live["C"]["colliders"],
            "FURN: corrected furniture geometry and colliders identical across A/B/C batching variants",
            {k: furn_sig(live[k]) for k in ["A", "B", "C"]},
        )
        c.ok(
            not errors and not all(live_errors.values()),
            "FURN: zero console/page errors",
            (errors, live_errors),
        )
        b.close()
    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
