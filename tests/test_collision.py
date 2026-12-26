"""Wall collision + doorway passability + stair walkability + clipping + grid.

Guards the manual-test findings fixed on 26 December 2026:
- walls did not collide at all (WALL_COLLISION was false) and the camera's
  0.5 m near plane sliced through geometry at the walker's 0.33 m radius;
- two grids were visible in orbit (a static CSS grid behind the alpha
  canvas + the 3D GridHelper) — the CSS one is removed;
- furniture could block legitimate doorways: office row partitions were
  placed without keep-out checks, the reception portal's glass leaves
  registered colliders in the doorway plane, and the room-based stair-c
  flight registered colliders unlike the floor.cores path (FIX-02).

Method: drive the real built colliders via walk._resolve — the same
resolver the live walker uses. Doorway passage is checked at both wall
copies and the boundary; walls are sampled away from declared doors.
"""

from playwright.sync_api import sync_playwright

from helpers import ARGS, URL

SURVEY = r"""
async () => {
  const m = await import('/js/data.js');
  const FLOORS = m.FLOORS;
  let X1 = Infinity, Y1 = Infinity, X2 = -Infinity, Y2 = -Infinity;
  FLOORS.forEach(f => f.rooms.forEach(r => {
    X1 = Math.min(X1, r.x[0]); Y1 = Math.min(Y1, r.x[1]);
    X2 = Math.max(X2, r.x[2]); Y2 = Math.max(Y2, r.x[3]);
  }));
  const wx = (px) => (px - X1) * (70 / (X2 - X1)) - 35;
  const wz = (py) => (py - Y1) * (35 / (Y2 - Y1)) - 17.5;
  const T = 0.14;
  const walk = window.__mawar.walk;
  const res = (x, z) => {
    const p = walk._resolve(x, z);
    return Math.abs(p[0] - x) < 0.02 && Math.abs(p[1] - z) < 0.02;
  };

  const out = { doors: { total: 0, blocked: [] },
                walls: { checked: 0, passable: [] },
                stairs: { samples: 0, blocked: [] } };
  FLOORS.forEach((f) => {
    window.__mawar.selectFloor(f.id);
    const entities = f.rooms.slice();
    (f.cores || []).forEach((c) => entities.push(c));
    entities.forEach((room) => {
      const x1 = wx(room.x[0]), x2 = wx(room.x[2]);
      const z1 = wz(room.x[1]), z2 = wz(room.x[3]);
      (room.doors || []).forEach((d) => {
        const side = d[0], at = d[1];
        out.doors.total++;
        const isX = side === 'n' || side === 's';
        const along = isX ? wx(at) : wz(at);
        const line = side === 'n' ? z1 : side === 's' ? z2 : side === 'w' ? x1 : x2;
        const pts = isX
          ? [[along, line - T / 2], [along, line], [along, line + T / 2]]
          : [[line - T / 2, along], [line, along], [line + T / 2, along]];
        const blocked = pts.filter((p) => !res(p[0], p[1])).length;
        if (blocked) {
          out.doors.blocked.push({ floor: f.id, room: room.id, side: side, at: at, pts: blocked });
        }
      });
      const sides = [['n', z1, x1, x2], ['s', z2, x1, x2], ['w', x1, z1, z2], ['e', x2, z1, z2]];
      sides.forEach(([side, line, a, b]) => {
        const doorsHere = (room.doors || []).filter((d) => d[0] === side)
          .map((d) => ({ c: (side === 'n' || side === 's' ? wx(d[1]) : wz(d[1])), hw: (d[2] || 3.2) / 2 }));
        for (let t = 0.1; t < 0.99; t += 0.1) {
          const p = a + (b - a) * t;
          if (doorsHere.some((d) => Math.abs(d.c - p) < d.hw + 0.45)) continue;
          const isX = side === 'n' || side === 's';
          const px = isX ? p : line + (side === 'w' ? T / 2 : -T / 2);
          const pz = isX ? line + (side === 'n' ? T / 2 : -T / 2) : p;
          out.walls.checked++;
          if (res(px, pz)) {
            out.walls.passable.push({ floor: f.id, room: room.id, side: side, p: [px, pz] });
          }
        }
      });
    });
    walk.stairTriggers.forEach((t) => {
      const b = t.down, u = t.up;
      for (let k = 0.2; k <= 1.0; k += 0.2) {
        const x = b.x + (u.x - b.x) * k * 0.5;
        const z = b.z + (u.z - b.z) * k * 0.5;
        out.stairs.samples++;
        if (!res(x, z)) {
          out.stairs.blocked.push({ floor: f.id, trig: t.coreKey || t.id, at: [x, z] });
        }
      }
    });
  });
  window.__mawar.selectFloor('ground');
  return out;
}
"""


def run():
    from helpers import Check

    c = Check("COLLISION")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL)
        page.wait_for_function("window.__mawar && window.__mawar.renderer")
        page.wait_for_timeout(600)

        out = page.evaluate(SURVEY)
        c.ok(
            not out["doors"]["blocked"] and out["doors"]["total"] >= 80,
            "every declared doorway is passable on all four floors (%d doors)"
            % out["doors"]["total"],
            out["doors"]["blocked"][:5],
        )
        c.ok(
            not out["walls"]["passable"] and out["walls"]["checked"] >= 800,
            "walls are solid everywhere (%d samples)" % out["walls"]["checked"],
            out["walls"]["passable"][:5],
        )
        c.ok(
            not out["stairs"]["blocked"] and out["stairs"]["samples"] >= 40,
            "stair flights stay walkable, incl. the room-based stair-c (%d samples)"
            % out["stairs"]["samples"],
            out["stairs"]["blocked"][:5],
        )

        # walk near plane: the walker keeps 0.33 m from geometry, so the
        # clip plane must be nearer than that in walk mode
        near_orbit = page.evaluate("() => window.__mawar.camera.near")
        c.ok(abs(near_orbit - 0.5) < 0.01, "orbit near plane stays 0.5", near_orbit)
        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(400)
        near_walk = page.evaluate("() => window.__mawar.camera.near")
        c.ok(
            near_walk < 0.33,
            "walk near plane is inside the collision radius",
            near_walk,
        )

        # walking still works with wall colliders active
        pos0 = page.evaluate(
            "() => [window.__mawar.camera.position.x, window.__mawar.camera.position.z]"
        )
        page.keyboard.down("w")
        page.wait_for_timeout(700)
        page.keyboard.up("w")
        pos1 = page.evaluate(
            "() => [window.__mawar.camera.position.x, window.__mawar.camera.position.z]"
        )
        moved = ((pos1[0] - pos0[0]) ** 2 + (pos1[1] - pos0[1]) ** 2) ** 0.5
        c.ok(moved > 0.5, "walker still moves with walls solid (%.2f m)" % moved)

        # single grid: no CSS grid behind the canvas, GridHelper present
        bg = page.evaluate(
            "() => getComputedStyle(document.getElementById('stage')).backgroundImage"
        )
        c.ok(
            bg == "none",
            "no static CSS background grid on the stage",
            bg,
        )
        has_grid = page.evaluate(
            "() => window.__mawar.scene.children.some((o) => o.type === 'GridHelper')"
        )
        c.ok(has_grid, "the perspective 3D GridHelper is retained")

        # z-fighting guard (monitors / wall accents): suspend the app loop,
        # render a fixed close camera, nudge it by a sub-pixel epsilon and
        # re-render. Depth-ambiguous surfaces flip between the two frames;
        # strong colour swaps are the signature (was ~700 hot pixels with
        # the coplanar monitor faces and overlapping accent bands).
        page.evaluate("() => window.__mawar.setMode('orbit')")
        page.wait_for_timeout(400)
        page.evaluate("() => window.__mawar.selectFloor('first')")
        page.wait_for_timeout(400)
        page.evaluate(
            """() => {
                window.__raf = window.requestAnimationFrame.bind(window);
                window.requestAnimationFrame = () => 0;
                return true;
            }"""
        )
        page.wait_for_timeout(200)
        page.evaluate(
            """() => {
                const cam = window.__mawar.camera;
                cam.position.set(10, 18, 26);
                window.__mawar.controls.target.set(5, 1.4, 0);
                cam.near = 0.12;
                cam.updateProjectionMatrix();
                window.__mawar.renderer.render(window.__mawar.scene, cam);
                return true;
            }"""
        )
        import io

        from PIL import Image, ImageChops

        fa = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
        page.evaluate(
            """() => {
                const cam = window.__mawar.camera;
                cam.position.x += 0.002;
                cam.updateProjectionMatrix();
                window.__mawar.renderer.render(window.__mawar.scene, cam);
                return true;
            }"""
        )
        fb = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
        diff = ImageChops.difference(fa, fb)
        strong = sum(1 for p in diff.getdata() if max(p) > 100)
        c.ok(
            strong <= 50,
            "no z-fighting at the close orbit view (epsilon frame diff: %d strong-swap pixels)"
            % strong,
            strong,
        )
        c.ok(not errors, "no console/page errors", errors)
        ctx.close()
        b.close()
    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
