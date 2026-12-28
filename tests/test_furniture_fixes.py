"""Additional Session 04C furniture fixes regression checks.

Covers owner-reported findings after PERF-10/chair acceptance:
1. NOC & Main Server Room: four server racks moved clear of the single
   operator's sightline to the Grafana video wall, along the west wall with
   access gaps and door clearance preserved; video wall resized to fit below
   the 2.7 m ceiling; equipment counts unchanged.
2. Conference Room: all 14 chairs (unchanged count/capacity label) face the
   table; solid-block table replaced by thin tabletop + apron + trestle legs
   and foot rails with legroom; original table footprint still blocked for
   the walker.
3. Seminar backstage: cabinets oriented/flush to the east wall without
   coplanar z-fighting faces; staging tables realistic thin tops + metal legs
   with legroom and preserved footprint collider; chairs face tables; spare
   chairs aligned along west wall facing into the room.
4. Seminar Room: all chairs face the north-wall presentation screen.
5. A/B/C live parity: draw counts/triangles/programs/textures/colliders
   preserved across variants; zero errors.
"""

from playwright.sync_api import sync_playwright

from helpers import ARGS, URL

BASE = URL.split("?")[0]

UNIT_JS = r"""async () => {
  const d = await import('/js/data.js');
  const f = await import('/js/furniture.js');
  const m = window.__mawar;
  const F = d.FLOORS;
  let X1 = 1e9, Y1 = 1e9, X2 = -1e9, Y2 = -1e9;
  F.forEach((fl) => fl.rooms.forEach((r) => {
    X1 = Math.min(X1, r.x[0]); Y1 = Math.min(Y1, r.x[1]);
    X2 = Math.max(X2, r.x[2]); Y2 = Math.max(Y2, r.x[3]);
  }));
  const SX = 70 / (X2 - X1), SY = 35 / (Y2 - Y1);
  const wx = (p) => (p - X1) * SX - 35;
  const wz = (p) => (p - Y1) * SY - 17.5;
  const aabb = (b) => {
    if (b.cyl) return { x1: b.x - b.rt, x2: b.x + b.rt, z1: b.z - b.rt, z2: b.z + b.rt };
    const c = Math.abs(Math.cos(b.ry || 0)), s = Math.abs(Math.sin(b.ry || 0));
    const hx = (b.w * c + b.d * s) / 2, hz = (b.w * s + b.d * c) / 2;
    return { x1: b.x - hx, x2: b.x + hx, z1: b.z - hz, z2: b.z + hz, cx: b.x, cz: b.z, w: b.w, h: b.h, d: b.d };
  };
  const overlap2d = (a, b, pad) => {
    const p = pad || 0;
    return !(a.x2 + p <= b.x1 || b.x2 + p <= a.x1 || a.z2 + p <= b.z1 || b.z2 + p <= a.z1);
  };
  const segAABB = (ax, az, bx, bz, r) => {
    const dx = bx - ax, dz = bz - az;
    let t0 = 0, t1 = 1;
    const clip = (p, q) => {
      if (Math.abs(p) < 1e-12) return q >= 0;
      const t = q / p;
      if (p < 0) { if (t > t1) return false; if (t > t0) t0 = t; }
      else { if (t < t0) return false; if (t < t1) t1 = t; }
      return true;
    };
    return clip(-dx, ax - r.x1) && clip(dx, r.x2 - ax) && clip(-dz, az - r.z1) && clip(dz, r.z2 - az) && t0 <= t1;
  };
  const cap = (fid, id) => {
    m.selectFloor(fid);
    const rect = m.walk.roomRects.find((r) => r.id === id).rect;
    const room = F.find((fl) => fl.id === fid).rooms.find((r) => r.id === id);
    const boxes = [], blocks = [];
    const B = {
      box(k, w, h, dd, x, y, z, ry, solid) {
        if (w <= 0 || h <= 0 || dd <= 0) return;
        boxes.push({ k, w, h, d: dd, x, y, z, ry: ry || 0, solid: solid !== false });
      },
      cyl(k, rt, rb, h, x, y, z) { boxes.push({ k, cyl: true, rt, rb, h, x, y, z }); },
      sph() {},
      block(x, z, w, dd) { blocks.push({ x, z, w, d: dd }); },
      build() { return {}; },
      colliders() { return []; },
    };
    f.furnishRoom(B, room, rect, []);
    const doors = (room.doors || []).map((dd) => {
      const side = dd[0], at = dd[1], width = dd[2] || 3.2;
      let x, z;
      if (side === 'n') { x = wx(at); z = rect.z1; }
      else if (side === 's') { x = wx(at); z = rect.z2; }
      else if (side === 'w') { x = rect.x1; z = wz(at); }
      else { x = rect.x2; z = wz(at); }
      return { side, x, z, width };
    });
    return { rect, room, boxes, blocks, doors };
  };
  const chairsOf = (boxes) => {
    const seats = boxes.filter((c) => c.k === 'chair' && !c.cyl && Math.abs(c.h - 0.09) < 0.02);
    const backs = boxes.filter((c) => c.k === 'chair' && !c.cyl && Math.abs(c.h - 0.56) < 0.02);
    const out = [];
    for (const s of seats) {
      const b = backs.find((x) => Math.hypot(x.x - s.x, x.z - s.z) < 0.3);
      if (!b) continue;
      const bx = b.x - s.x, bz = b.z - s.z;
      const bl = Math.hypot(bx, bz) || 1;
      // facing = opposite of backrest offset
      out.push({ sx: s.x, sz: s.z, bx: b.x, bz: b.z, fx: -bx / bl, fz: -bz / bl, back: b });
    }
    return out;
  };
  const coplanarOverlap = (boxes) => {
    const hits = [];
    const bb = boxes.filter((c) => !c.cyl && c.k !== 'rubber').map((c) => ({
      c, x1: c.x - c.w / 2, x2: c.x + c.w / 2, y1: c.y - c.h / 2, y2: c.y + c.h / 2, z1: c.z - c.d / 2, z2: c.z + c.d / 2,
    }));
    for (let i = 0; i < bb.length; i++) for (let j = i + 1; j < bb.length; j++) {
      const a = bb[i], b = bb[j];
      if (a.c.k === b.c.k) continue;
      const ov = (u1, u2, v1, v2) => Math.min(u2, v2) - Math.max(u1, v1) > 1e-5;
      const eq = (u, v) => Math.abs(u - v) < 1e-6;
      let cop = false;
      if ((eq(a.x1, b.x1) || eq(a.x1, b.x2) || eq(a.x2, b.x1) || eq(a.x2, b.x2)) && ov(a.y1, a.y2, b.y1, b.y2) && ov(a.z1, a.z2, b.z1, b.z2)) cop = true;
      if ((eq(a.y1, b.y1) || eq(a.y1, b.y2) || eq(a.y2, b.y1) || eq(a.y2, b.y2)) && ov(a.x1, a.x2, b.x1, b.x2) && ov(a.z1, a.z2, b.z1, b.z2)) cop = true;
      if ((eq(a.z1, b.z1) || eq(a.z1, b.z2) || eq(a.z2, b.z1) || eq(a.z2, b.z2)) && ov(a.x1, a.x2, b.x1, b.x2) && ov(a.y1, a.y2, b.y1, b.y2)) cop = true;
      if (cop) hits.push([a.c.k, b.c.k, +a.c.x.toFixed(2), +a.c.y.toFixed(2), +a.c.z.toFixed(2), +b.c.x.toFixed(2), +b.c.y.toFixed(2), +b.c.z.toFixed(2)]);
    }
    return hits;
  };

  // ---------------- NOC ----------------
  const noc = cap('ground', 'g-noc');
  const racks = noc.boxes.filter((c) => c.k === 'rack' && c.h > 1.5).map(aabb).sort((a, b) => a.z1 - b.z1);
  const screen = noc.boxes.find((c) => c.k === 'boardDash');
  const seat = noc.boxes.find((c) => c.k === 'chair' && !c.cyl && Math.abs(c.h - 0.09) < 0.02);
  const wallSight = screen ? [screen.x - screen.w / 2, screen.x, screen.x + screen.w / 2].map((x) => segAABB(seat.x, seat.z, x, screen.z, { x1: 0, x2: 0, z1: 0, z2: 0 })) : null;
  const rackSight = [];
  if (screen && seat) {
    for (const rk of racks) {
      let blocked = false;
      for (const x of [screen.x - screen.w / 2, screen.x - screen.w / 4, screen.x, screen.x + screen.w / 4, screen.x + screen.w / 2]) {
        if (segAABB(seat.x, seat.z, x, screen.z, rk)) blocked = true;
      }
      rackSight.push(blocked);
    }
  }
  const nocDoorZones = noc.doors.map((dr) => {
    const half = dr.width / 2 + 0.6, deep = 1.3 + 0.5;
    if (dr.side === 'w') return { x1: noc.rect.x1 - 0.5, x2: noc.rect.x1 + deep, z1: dr.z - half, z2: dr.z + half };
    if (dr.side === 'e') return { x1: noc.rect.x2 - deep, x2: noc.rect.x2 + 0.5, z1: dr.z - half, z2: dr.z + half };
    if (dr.side === 'n') return { x1: dr.x - half, x2: dr.x + half, z1: noc.rect.z1 - 0.5, z2: noc.rect.z1 + deep };
    return { x1: dr.x - half, x2: dr.x + half, z1: noc.rect.z2 - deep, z2: noc.rect.z2 + 0.5 };
  });
  const nocRackDoorHits = [];
  for (const rk of racks) for (const dz of nocDoorZones) if (overlap2d(rk, dz, 0)) nocRackDoorHits.push([rk, dz]);
  const gaps = [];
  for (let i = 1; i < racks.length; i++) gaps.push(+(racks[i].z1 - racks[i - 1].z2).toFixed(3));
  const maxTop = Math.max(...noc.boxes.filter((c) => !c.cyl).map((c) => c.y + c.h / 2));
  const frontZones = racks.map((rk) => ({ x1: rk.x2 + 0.05, x2: rk.x2 + 0.85, z1: rk.z1, z2: rk.z2 }));
  const rackFrontObstructions = [];
  for (const fz of frontZones) for (const b of noc.boxes) {
    if (['rack', 'rackfac', 'led', 'metal', 'rubber'].includes(b.k)) continue;
    const bb = aabb(b);
    if (overlap2d(bb, fz, 0)) rackFrontObstructions.push([fz, bb]);
  }
  const nocResult = {
    rect: noc.rect,
    rackCount: racks.length,
    racks,
    gaps,
    wallGap: racks.length ? +(racks[0].x1 - (noc.rect.x1 + 0.14)).toFixed(3) : null,
    rackRy: noc.boxes.filter((c) => c.k === 'rack' && c.h > 1.5).map((c) => +c.ry.toFixed(4)),
    rackDoorHits: nocRackDoorHits.length,
    rackSightBlocked: rackSight,
    rackFrontObstructions: rackFrontObstructions.length,
    screen: screen ? { w: screen.w, h: screen.h, y: screen.y, top: +(screen.y + screen.h / 2).toFixed(3), bottom: +(screen.y - screen.h / 2).toFixed(3), z: +screen.z.toFixed(3) } : null,
    maxTop,
    counts: {
      rackfac: noc.boxes.filter((c) => c.k === 'rackfac').length,
      led: noc.boxes.filter((c) => c.k === 'led').length,
      consoleBase: noc.boxes.filter((c) => c.k === 'rack' && c.h < 0.5).length,
      operatorDesks: noc.boxes.filter((c) => c.k === 'deskTop').length,
      screens: noc.boxes.filter((c) => c.k === 'screenLab').length,
      seats: noc.boxes.filter((c) => c.k === 'chair' && !c.cyl && Math.abs(c.h - 0.09) < 0.02).length,
    },
    operatorSeat: seat ? [+seat.x.toFixed(3), +seat.z.toFixed(3)] : null,
  };

  // ---------------- Conference ----------------
  const conf = cap('third', 't-conf');
  const confChairs = chairsOf(conf.boxes);
  const confCenter = { x: conf.rect.x1 + (conf.rect.x2 - conf.rect.x1) / 2, z: conf.rect.z1 + (conf.rect.z2 - conf.rect.z1) / 2 };
  const confTop = conf.boxes.find((c) => c.k === 'wood' && !c.cyl && c.h <= 0.1 && c.w > 4);
  const confLegs = conf.boxes.filter((c) => c.k === 'wood' && !c.cyl && c.h >= 0.6 && c.w <= 0.2);
  const confFeet = conf.boxes.filter((c) => c.k === 'metal' && !c.cyl && c.y < 0.1 && c.d > 1);
  const solidBlocks = conf.boxes.filter((c) => !c.cyl && c.h >= 0.5 && c.w > 3 && c.d > 1);
  const confFacing = confChairs.map((ch) => {
    // direction from seat to nearest point on the tabletop rectangle
    const tx1 = confTop.x - confTop.w / 2, tx2 = confTop.x + confTop.w / 2;
    const tz1 = confTop.z - confTop.d / 2, tz2 = confTop.z + confTop.d / 2;
    const px = Math.max(tx1, Math.min(tx2, ch.sx));
    const pz = Math.max(tz1, Math.min(tz2, ch.sz));
    const dx = px - ch.sx, dz = pz - ch.sz;
    const dl = Math.hypot(dx, dz) || 1;
    return +((ch.fx * dx + ch.fz * dz) / dl).toFixed(5);
  });
  const confResult = {
    rect: conf.rect,
    center: confCenter,
    chairCount: confChairs.length,
    facingDots: confFacing,
    top: confTop ? { w: +confTop.w.toFixed(2), h: +confTop.h.toFixed(2), d: +confTop.d.toFixed(2), y: +confTop.y.toFixed(2) } : null,
    legCount: confLegs.length,
    footCount: confFeet.length,
    solidBlockCount: solidBlocks.length,
    blocks: conf.blocks,
    data: { count: conf.room.furn.count, name: conf.room.name, desc: conf.room.desc },
  };

  // ---------------- Backstage ----------------
  const bs = cap('first', 'f-backstage');
  const cabBodies = bs.boxes.filter((c) => c.k === 'part' && !c.cyl && c.h > 1.8);
  const cabTops = bs.boxes.filter((c) => c.k === 'wood' && !c.cyl && Math.abs(c.h - 0.08) < 0.02 && c.d > 1);
  const bsChairs = chairsOf(bs.boxes);
  const bsTablesTop = bs.boxes.filter((c) => c.k === 'wood' && !c.cyl && c.h <= 0.1 && c.w > 2.2);
  const bsLegs = bs.boxes.filter((c) => c.k === 'metal' && !c.cyl && Math.abs(c.h - 0.72) < 0.02 && Math.abs(c.w - 0.06) < 0.01);
  const bsRails = bs.boxes.filter((c) => c.k === 'metal' && !c.cyl && Math.abs(c.h - 0.04) < 0.01 && c.w > 2);
  const bsSolidTables = bs.boxes.filter((c) => !c.cyl && c.h >= 0.5 && c.w > 2.2);
  const spareXRef = bs.rect.x1 + 0.14 + 0.40;
  const staging = bsChairs.filter((ch) => ch.sx > spareXRef + 0.8);
  const spare = bsChairs.filter((ch) => ch.sx <= spareXRef + 0.8);
  const bsResult = {
    rect: bs.rect,
    cabBodies: cabBodies.map((c) => ({
      x: +c.x.toFixed(3), z: +c.z.toFixed(3), w: c.w, h: c.h, d: c.d,
      eastGap: +((bs.rect.x2 - 0.14) - (c.x + c.w / 2)).toFixed(3),
    })),
    cabTops: cabTops.map((c) => ({ x: +c.x.toFixed(3), z: +c.z.toFixed(3), w: c.w, h: c.h, d: c.d })),
    coplanarHits: coplanarOverlap(bs.boxes),
    tableCount: bsTablesTop.length,
    tableTops: bsTablesTop.map((c) => ({ x: +c.x.toFixed(3), z: +c.z.toFixed(3), w: c.w, h: c.h, d: c.d, solid: c.solid })),
    legCount: bsLegs.length,
    railCount: bsRails.length,
    solidTableBlocks: bsSolidTables.length,
    blocks: bs.blocks,
    chairCount: bsChairs.length,
    stagingCount: staging.length,
    spareCount: spare.length,
    stagingFacingNorthDots: staging.map((ch) => +(-ch.fz).toFixed(5)),
    spareFacingEastDots: spare.map((ch) => +ch.fx.toFixed(5)),
    spareXs: spare.map((ch) => +ch.sx.toFixed(3)),
    spareBackMinX: spare.length ? +(Math.min(...spare.map((ch) => ch.bx)) - 0.04).toFixed(3) : null,
    westWallInner: +(bs.rect.x1 + 0.14).toFixed(3),
  };

  // ---------------- Seminar ----------------
  const sem = cap('first', 'f-seminar');
  const semChairs = chairsOf(sem.boxes);
  const semScreen = sem.boxes.find((c) => c.k === 'boardSlide');
  const semResult = {
    rect: sem.rect,
    chairCount: semChairs.length,
    facingNorthDots: semChairs.map((ch) => +(-ch.fz).toFixed(5)),
    backrestRy: semChairs.map((ch) => +ch.back.ry.toFixed(4)),
    screen: semScreen ? { x: +semScreen.x.toFixed(2), z: +semScreen.z.toFixed(2), w: semScreen.w, h: semScreen.h, top: +(semScreen.y + semScreen.h / 2).toFixed(2) } : null,
  };

  return { noc: nocResult, conf: confResult, backstage: bsResult, seminar: semResult };
}"""

LIVE_JS = r"""() => {
  const m = window.__mawar, r = m.renderer, s = m.scene;
  m.setMode('orbit');
  const floors = {};
  for (const fid of ['ground', 'first', 'second', 'third']) {
    m.selectFloor(fid);
    s.updateMatrixWorld(true);
    r.render(s, m.camera); r.render(s, m.camera); r.render(s, m.camera);
    let meshes = 0;
    s.traverse((o) => { if (o.isMesh) meshes++; });
    floors[fid] = {
      draws: r.info.render.calls, tris: r.info.render.triangles, meshes,
      colliders: m.walk.count,
      programs: r.info.programs ? r.info.programs.length : null,
      memory: { geometries: r.info.memory.geometries, textures: r.info.memory.textures },
    };
  }
  m.selectFloor('ground');
  const wall = m.walk.roomRects.find((x) => x.id === 'g-noc').rect;
  const ring = [];
  // operator view clearance: sample points on sightline between operator and wall
  const tx = wall.x2 - 3.4, tz = wall.z2 - 3.6;
  return { floors, batchVariant: m.batchInfo.variant, defaultVariant: m.batchInfo.productionDefault };
}"""


def run():
    from helpers import Check

    c = Check("FURN2")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE + "?batch=off")
        page.wait_for_function(
            "window.__mawar && window.__mawar.renderer", timeout=30000
        )
        page.wait_for_timeout(700)
        u = page.evaluate(UNIT_JS)
        ctx.close()

        # ---- 1. NOC ----
        n = u["noc"]
        c.ok(
            n["rackCount"] == 4
            and n["counts"]["rackfac"] == 40
            and n["counts"]["led"] == 40
            and n["counts"]["consoleBase"] == 1
            and n["counts"]["operatorDesks"] == 1
            and n["counts"]["screens"] == 1
            and n["counts"]["seats"] == 1,
            "NOC: four server racks + operator desk + Grafana screen equipment counts preserved",
            n["counts"],
        )
        c.ok(
            all(not x for x in n["rackSightBlocked"])
            and n["rackSightBlocked"]
            and len(n["rackSightBlocked"]) == 4
            and n["rackDoorHits"] == 0
            and n["rackFrontObstructions"] == 0,
            "NOC: racks leave the operator->Grafana video-wall sightline clear, door clearance and front access clear",
            {
                "blocked": n["rackSightBlocked"],
                "doorHits": n["rackDoorHits"],
                "front": n["rackFrontObstructions"],
            },
        )
        c.ok(
            n["rackCount"] == 4
            and all(abs(ry - 1.5708) < 1e-3 for ry in n["rackRy"])
            and n["wallGap"] >= 0.2
            and len(n["gaps"]) == 3
            and min(n["gaps"]) >= 0.8,
            "NOC: racks aligned along west wall facing east with >=0.8 m access gaps and wall clearance",
            {"wallGap": n["wallGap"], "gaps": n["gaps"], "ry": n["rackRy"]},
        )
        c.ok(
            n["screen"] is not None
            and n["screen"]["h"] <= 1.9
            and n["screen"]["top"] <= 2.65
            and n["screen"]["top"] < 2.7
            and n["screen"]["bottom"] >= 0.3
            and n["maxTop"] <= 2.65,
            "NOC: Grafana video wall resized to fit below the 2.7 m ceiling (top %.2f m)"
            % (n["screen"]["top"] if n["screen"] else -1),
            {"screen": n["screen"], "maxTop": n["maxTop"]},
        )

        # ---- 2. Conference ----
        cf = u["conf"]
        c.ok(
            cf["chairCount"] == 14
            and cf["data"]["count"] == 14
            and "30 pax" in cf["data"]["name"]
            and all(d > 0.9 for d in cf["facingDots"])
            and len(cf["facingDots"]) == 14,
            "Conference: all 14 existing chairs (count/capacity unchanged) now face the table centre",
            {
                "count": cf["chairCount"],
                "minFacingDot": min(cf["facingDots"]) if cf["facingDots"] else None,
                "data": cf["data"],
            },
        )
        c.ok(
            cf["top"] is not None
            and cf["top"]["h"] <= 0.1
            and cf["legCount"] >= 4
            and cf["footCount"] >= 2
            and cf["solidBlockCount"] == 0
            and len(cf["blocks"]) == 1
            and abs(cf["blocks"][0]["w"] - 5.6) < 0.01
            and abs(cf["blocks"][0]["d"] - 2.0) < 0.01,
            "Conference: realistic thin tabletop + apron/trestle legs/foot rails replace solid block; footprint collider preserved",
            {
                "top": cf["top"],
                "legs": cf["legCount"],
                "feet": cf["footCount"],
                "solid": cf["solidBlockCount"],
                "blocks": cf["blocks"],
            },
        )

        # ---- 3. Backstage ----
        bs = u["backstage"]
        c.ok(
            len(bs["cabBodies"]) == 4
            and len(bs["cabTops"]) == 4
            and all(
                x["eastGap"] >= 0 and x["eastGap"] <= 0.1 and x["w"] < x["d"]
                for x in bs["cabBodies"]
            )
            and len(bs["coplanarHits"]) == 0,
            "Backstage: four cabinets flush to east wall, depth/width oriented correctly, no coplanar z-fighting faces",
            {
                "bodies": bs["cabBodies"],
                "tops": bs["cabTops"],
                "coplanar": bs["coplanarHits"][:4],
            },
        )
        c.ok(
            bs["tableCount"] == 3
            and all(
                t["h"] <= 0.1 and t["w"] > 2.2 and t["solid"] is False
                for t in bs["tableTops"]
            )
            and bs["legCount"] == 12
            and bs["railCount"] == 6
            and bs["solidTableBlocks"] == 0
            and len(bs["blocks"]) == 3
            and all(
                abs(bl["w"] - 2.4) < 0.01 and abs(bl["d"] - 0.8) < 0.01
                for bl in bs["blocks"]
            ),
            "Backstage: staging tables realistic thin tops + metal legs/rails with legroom; original collider footprint preserved",
            {
                "tables": bs["tableTops"],
                "legs": bs["legCount"],
                "rails": bs["railCount"],
                "blocks": bs["blocks"],
            },
        )
        c.ok(
            bs["chairCount"] == 12
            and bs["stagingCount"] == 9
            and bs["spareCount"] == 3
            and all(d > 0.999 for d in bs["stagingFacingNorthDots"])
            and all(d > 0.999 for d in bs["spareFacingEastDots"])
            and bs["spareBackMinX"] >= bs["westWallInner"]
            and max(bs["spareXs"]) - min(bs["spareXs"]) < 0.01,
            "Backstage: staging chairs face tables, spare chairs aligned along west wall facing into room",
            {
                "staging": bs["stagingCount"],
                "spare": bs["spareCount"],
                "spareXs": bs["spareXs"],
                "wall": bs["westWallInner"],
                "backMin": bs["spareBackMinX"],
            },
        )

        # ---- 4. Seminar ----
        sm = u["seminar"]
        c.ok(
            sm["chairCount"] >= 40
            and all(d > 0.999 for d in sm["facingNorthDots"])
            and all(abs(ry) < 1e-3 for ry in sm["backrestRy"])
            and sm["screen"] is not None,
            "Seminar: all %d existing chairs face the north-wall presentation screen (previously all faced south)"
            % sm["chairCount"],
            {
                "n": sm["chairCount"],
                "minDot": min(sm["facingNorthDots"]) if sm["facingNorthDots"] else None,
                "screen": sm["screen"],
            },
        )

        # ---- 5. Live A/B/C parity + no regressions ----
        live = {}
        live_err = {}
        for lab, q in [
            ("A", "?batch=off"),
            ("B", "?batch=floor"),
            ("C", "?batch=zone"),
        ]:
            ctx = b.new_context(viewport={"width": 1280, "height": 800})
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(BASE + q)
            pg.wait_for_function(
                "window.__mawar && window.__mawar.renderer", timeout=30000
            )
            pg.wait_for_timeout(700)
            live[lab] = pg.evaluate(LIVE_JS)
            live_err[lab] = errs
            ctx.close()
        exp_draws = {
            "ground": {"A": 253, "B": 188, "C": 197},
            "first": {"A": 170, "B": 124, "C": 130},
            "second": {"A": 175, "B": 129, "C": 135},
            "third": {"A": 172, "B": 126, "C": 132},
        }
        exp_tris = {"ground": 47412, "first": 37692, "third": 41916}
        parity_ok = True
        detail = {}
        for fl in ["ground", "first", "second", "third"]:
            base = live["A"]["floors"][fl]
            for lab in ["A", "B", "C"]:
                row = live[lab]["floors"][fl]
                if row["tris"] != base["tris"] or row["draws"] != exp_draws[fl][lab]:
                    parity_ok = False
                if row["colliders"] != base["colliders"]:
                    parity_ok = False
                detail.setdefault(fl, {})[lab] = {
                    "draws": row["draws"],
                    "tris": row["tris"],
                    "colliders": row["colliders"],
                }
            if fl in exp_tris and base["tris"] != exp_tris[fl]:
                parity_ok = False
        for lab in ["A", "B", "C"]:
            g = live[lab]["floors"]["ground"]
            f1 = live[lab]["floors"]["first"]
            if not (
                g["draws"] == exp_draws["ground"][lab]
                and g["tris"] == 47412
                and g["programs"] == 14
                and g["memory"]["textures"] == 15
                and g["colliders"] == 344
                and f1["programs"] == 14
                and f1["memory"]["textures"] == 16
            ):
                parity_ok = False
        c.ok(
            parity_ok
            and not errors
            and not any(live_err.values())
            and live["A"]["defaultVariant"] == "floor",
            "Furniture fixes: A/B/C per-floor triangle parity and draw budgets preserved, colliders identical across variants, zero errors",
            {
                "detail": detail,
                "live": {k: live[k]["floors"] for k in ["A", "B", "C"]},
                "errs": live_err,
            },
        )
        ctx.close()
        b.close()
    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
