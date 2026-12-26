"""Stair flows (Session 03d): prompt design, safe landings, ascent barrier,
deliberate re-entry, and monitor orientation.

Covers: current floor in the prompt title; blue primary "Go up to ...",
neutral "Go down to ..." and "Stay on this floor"; only valid destinations
shown; keyboard accessibility (arrows/Enter); landings on flat, collision-
free ground outside every trigger zone with residual input cleared; the
ascent cap (maxGround) that stops the climb past the near-plane-safe
height while retreat stays free; the eye cap under the 2.7 m ceiling; and
workstation monitors facing their chairs (first hit from the chair is the
emissive screen, not the bezel).
"""

from playwright.sync_api import sync_playwright

from helpers import ARGS, URL

FLOORS = ["ground", "first", "second", "third"]


def open_prompt(page, core):
    page.evaluate(
        """(core) => {
            window.__mawar.resetStairState();
            const w = window.__mawar.walk;
            const t = w.stairTriggers.find((tr) => (tr.coreKey || tr.id) === core);
            if (!t) return 'missing';
            w.spawn(t.down.x, t.down.z, 0, 0);
            return 'ok';
        }""",
        core,
    )
    for _ in range(12):
        page.wait_for_timeout(100)
        if page.evaluate(
            "() => document.getElementById('stairPrompt').classList.contains('show')"
        ):
            return True
    return False


def landing_state(page):
    return page.evaluate(
        """() => {
            const w = window.__mawar.walk;
            const zones = w.stairTriggers.map((t) => Math.min(
                Math.hypot(w.pos.x - t.up.x, w.pos.z - t.up.z),
                Math.hypot(w.pos.x - t.down.x, w.pos.z - t.down.z)));
            return {
                floor: document.getElementById('stageBadge').textContent.toLowerCase(),
                mode: window.__mawar.mode(),
                ground: w.floorAt(w.pos.x, w.pos.z),
                prompt: document.getElementById('stairPrompt').classList.contains('show'),
                minZone: Math.min(...zones),
                keys: w.keys.size,
            };
        }"""
    )


def run():
    from helpers import Check

    c = Check("STAIRS")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL)
        page.wait_for_function("window.__mawar && window.__mawar.renderer")
        page.wait_for_timeout(700)
        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(400)

        # ---------- prompt design + button validity per floor ----------
        for fi, floor in enumerate(FLOORS):
            page.evaluate("(f) => window.__mawar.selectFloor(f)", floor)
            page.wait_for_timeout(400)
            core = page.evaluate(
                "() => window.__mawar.walk.stairTriggers[0].coreKey || window.__mawar.walk.stairTriggers[0].id"
            )
            if not open_prompt(page, core):
                c.ok(False, "%s: stair prompt opens" % floor)
                continue
            st = page.evaluate(
                """() => ({
                    title: document.getElementById('stairTitle').textContent,
                    upShown: document.getElementById('stairUp').style.display !== 'none',
                    up: document.getElementById('stairUp').textContent,
                    downShown: document.getElementById('stairDown').style.display !== 'none',
                    down: document.getElementById('stairDown').textContent,
                    stay: document.getElementById('stairStay').textContent,
                    focused: document.activeElement && document.activeElement.id,
                })"""
            )
            c.ok(
                floor.replace("ground", "ground").lower() in st["title"].lower(),
                "%s: prompt title shows the current floor" % floor,
                st["title"],
            )
            c.ok(
                st["upShown"] == (fi < 3),
                "%s: up button %s" % (floor, "shown" if fi < 3 else "hidden"),
                st,
            )
            c.ok(
                st["downShown"] == (fi > 0),
                "%s: down button %s" % (floor, "shown" if fi > 0 else "hidden"),
                st,
            )
            if fi < 3:
                want = (
                    FLOORS[fi + 1]
                    .replace("ground", "Ground")
                    .replace("first", "First")
                    .replace("second", "Second")
                    .replace("third", "Third")
                )
                c.ok(
                    want in st["up"],
                    "%s: up button names its destination" % floor,
                    st["up"],
                )
            c.ok(
                st["stay"].strip() == "Stay on this floor",
                "stay button label",
                st["stay"],
            )
            c.ok(
                st["focused"] == ("stairUp" if fi < 3 else "stairDown"),
                "%s: focus on the primary action" % floor,
                st["focused"],
            )

        # ---------- transitions: every core on every floor, both ways ----------
        for fi, floor in enumerate(FLOORS):
            page.evaluate("(f) => window.__mawar.selectFloor(f)", floor)
            page.wait_for_timeout(400)
            cores = page.evaluate(
                "() => window.__mawar.walk.stairTriggers.map((t) => t.coreKey || t.id)"
            )
            for core in cores:
                for direction in ("up", "down"):
                    delta = 1 if direction == "up" else -1
                    if fi + delta < 0 or fi + delta > 3:
                        continue
                    if not open_prompt(page, core):
                        c.ok(
                            False,
                            "%s/%s %s: prompt opens" % (floor, core, direction),
                        )
                        continue
                    btn = "stairUp" if direction == "up" else "stairDown"
                    page.evaluate("(b) => document.getElementById(b).click()", btn)
                    page.wait_for_timeout(700)
                    land = landing_state(page)
                    c.ok(
                        FLOORS[fi + delta] in land["floor"]
                        and land["mode"] == "walk"
                        and abs(land["ground"] - 0.3) < 0.01
                        and not land["prompt"]
                        and land["minZone"] > 2.0
                        and land["keys"] == 0,
                        "%s/%s %s: safe landing on %s"
                        % (floor, core, direction, FLOORS[fi + delta]),
                        land,
                    )
                    page.evaluate("(f) => window.__mawar.selectFloor(f)", floor)
                    page.wait_for_timeout(300)

        # ---------- deliberate re-entry from the landing ----------
        page.evaluate("(f) => window.__mawar.selectFloor(f)", "ground")
        page.wait_for_timeout(300)
        core = page.evaluate(
            "() => (window.__mawar.walk.stairTriggers.find((t) => (t.coreKey || t.id) === 'stair-c') || window.__mawar.walk.stairTriggers[0]).coreKey || 'stair-c'"
        )
        open_prompt(page, core)
        page.evaluate("() => document.getElementById('stairUp').click()")
        page.wait_for_timeout(700)
        land = landing_state(page)
        c.ok(
            "first" in land["floor"] and not land["prompt"] and land["minZone"] > 2.0,
            "landing after up: no prompt, outside zones",
            land,
        )
        page.evaluate(
            """() => {
                const w = window.__mawar.walk;
                const t = w.stairTriggers.find((tr) => (tr.coreKey || tr.id) === 'stair-c')
                    || w.stairTriggers[0];
                const cx = (t.up.x + t.down.x) / 2, cz = (t.up.z + t.down.z) / 2;
                w.spawn(w.pos.x, w.pos.z, Math.atan2(-(cx - w.pos.x), -(cz - w.pos.z)), 0);
                return true;
            }"""
        )
        page.keyboard.down("w")
        reentered = False
        for _ in range(30):
            page.wait_for_timeout(120)
            if page.evaluate(
                "() => document.getElementById('stairPrompt').classList.contains('show')"
            ):
                reentered = True
                break
        page.keyboard.up("w")
        c.ok(reentered, "deliberate re-entry into the zone re-opens the prompt")
        if reentered:
            st = page.evaluate(
                "() => document.getElementById('stairTitle').textContent"
            )
            c.ok("first" in st.lower(), "re-entry prompt shows the new floor", st)

        # ---------- ascent barrier + eye cap (ground, flight 2) ----------
        page.evaluate("(f) => window.__mawar.selectFloor(f)", "ground")
        page.wait_for_timeout(300)
        info = page.evaluate(
            """() => {
                const w = window.__mawar.walk;
                const t = w.stairTriggers.find((tr) => (tr.coreKey || tr.id) === 'stair-c')
                    || w.stairTriggers[0];
                const s = w.stairSurfaces.find((sf) => sf.top === t.up) || w.stairSurfaces[0];
                return { cxR: s.cxR, zLand1: s.zLand1 };
            }"""
        )
        page.evaluate(
            """(info) => {
                const w = window.__mawar.walk;
                w.spawn(info.cxR, info.zLand1 - 0.4, 0, -0.2);
                w.frozen = false;
                return true;
            }""",
            info,
        )
        raw_js = (
            "() => { const w = window.__mawar.walk; let g = 0.3; w.stairSurfaces.forEach"
            "((s) => { const h = s.heightAt(w.pos.x, w.pos.z); if (h > g) g = h; }); "
            "return { raw: g, eye: window.__mawar.camera.position.y }; }"
        )
        page.keyboard.down("w")
        max_eye, max_raw = 0, 0
        for _ in range(22):
            page.wait_for_timeout(100)
            s = page.evaluate(raw_js)
            max_eye = max(max_eye, s["eye"])
            max_raw = max(max_raw, s["raw"])
            if page.evaluate(
                "() => document.getElementById('stairPrompt').classList.contains('show')"
            ):
                page.evaluate("() => document.getElementById('stairStay').click()")
        page.keyboard.up("w")
        page.evaluate(
            """() => {
                const w = window.__mawar.walk;
                w.spawn(w.pos.x, w.pos.z, Math.PI, -0.2);
                w.frozen = false;
                return true;
            }"""
        )
        page.keyboard.down("w")
        raw_end = 9
        for _ in range(14):
            page.wait_for_timeout(100)
            raw_end = page.evaluate(raw_js)["raw"]
            if page.evaluate(
                "() => document.getElementById('stairPrompt').classList.contains('show')"
            ):
                page.evaluate("() => document.getElementById('stairStay').click()")
            if raw_end <= 0.31:
                break
        page.keyboard.up("w")
        c.ok(
            max_raw <= 2.01,
            "ascent stops at the cap (max raw ground %.2f <= 2.0)" % max_raw,
            max_raw,
        )
        c.ok(
            max_eye <= 2.5,
            "eye stays under the ceiling while climbing (max %.2f)" % max_eye,
            max_eye,
        )
        c.ok(
            raw_end <= 0.35,
            "retreat back down the flight stays free (raw %.2f)" % raw_end,
            raw_end,
        )

        # ---------- keyboard: arrows answer the prompt ----------
        page.evaluate("(f) => window.__mawar.selectFloor(f)", "ground")
        page.wait_for_timeout(300)
        open_prompt(page, core)
        page.keyboard.press("ArrowUp")
        page.wait_for_timeout(700)
        land = landing_state(page)
        c.ok(
            "first" in land["floor"] and not land["prompt"],
            "ArrowUp changes storey from the prompt",
            land,
        )

        # ---------- monitor orientation: chair-side first hit is the screen ----------
        page.evaluate("() => window.__mawar.selectFloor('first')")
        page.wait_for_timeout(400)
        res = page.evaluate(
            """async () => {
                const T = await import('/vendor/three.module.js');
                const m = await import('/js/data.js');
                const scene = window.__mawar.scene;
                const FLOORS = m.FLOORS;
                let X1 = Infinity, Y1 = Infinity, X2 = -Infinity, Y2 = -Infinity;
                FLOORS.forEach((f) => f.rooms.forEach((r) => {
                    X1 = Math.min(X1, r.x[0]); Y1 = Math.min(Y1, r.x[1]);
                    X2 = Math.max(X2, r.x[2]); Y2 = Math.max(Y2, r.x[3]);
                }));
                const wx = (px) => (px - X1) * (70 / (X2 - X1)) - 35;
                const wz = (py) => (py - Y1) * (35 / (Y2 - Y1)) - 17.5;
                const room = FLOORS[1].rooms.find((r) => r.id === 'f-offices');
                const rect = { x1: wx(room.x[0]), z1: wz(room.x[1]), x2: wx(room.x[2]), z2: wz(room.x[3]) };
                const r = { x1: rect.x1 + 1.1, z1: rect.z1 + 1.1, x2: rect.x2 - 1.1, z2: rect.z2 - 1.1 };
                const W = r.x2 - r.x1, D = r.z2 - r.z1;
                let perRow = Math.max(1, Math.floor(W / 3.4));
                let rows = Math.ceil(25 / perRow);
                while (rows * 3.7 > D - Math.min(3.2, D * 0.26) && perRow < 25) { perRow++; rows = Math.ceil(25 / perRow); }
                const pitchX = W / perRow, pitchZ = (D - Math.min(3.2, D * 0.26)) / rows;
                const out = [];
                for (const row of [0, 1]) {
                    const cz = r.z1 + pitchZ * (row + 0.5);
                    const face = row % 2 === 0 ? Math.PI : 0;
                    const cx = r.x1 + pitchX * 0.5;
                    const chx = cx - 0.72 * Math.sin(face), chz = cz + 0.72 * Math.cos(face);
                    const mox = cx, moz = cz - 0.22 * Math.cos(face);
                    const dir = new T.Vector3(mox - chx, 1.075 - 1.62, moz - chz).normalize();
                    const ray = new T.Raycaster(new T.Vector3(chx, 1.62, chz), dir, 0.05, 3);
                    const hit = ray.intersectObjects(scene.children, true)[0];
                    out.push({
                        row: row,
                        emissive: hit && hit.object.material.emissive
                            ? hit.object.material.emissive.getHexString() : null,
                        hasEmissiveMap: !!(
                            hit && hit.object.material.emissiveMap
                            && hit.object.material.emissiveMap.isTexture
                        ),
                        surfaceKey: hit && hit.object.material.userData
                            ? hit.object.material.userData.surfaceKey || null : null,
                    });
                }
                return out;
            }"""
        )
        # VIS-02D intentionally superseded the old flat-blue emissive screen
        # material (2b82d8). The office monitor now uses the procedural
        # content material: white emissive with an emissiveMap, surfaceKey
        # screenOffice; the first chair-side hit must still be the screen
        # (not the bezel), preserving the original orientation coverage.
        for r in res:
            c.ok(
                r["emissive"] == "ffffff"
                and r["hasEmissiveMap"]
                and r["surfaceKey"] == "screenOffice",
                "row-%s monitor faces its chair (first hit is the screen)" % r["row"],
                r,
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
