"""PERF-01..06 — performance foundation regression checks.

PERF-01 no font requests · PERF-03 frozen + invalidated shadow map ·
PERF-04 on-demand rendering (idle ~0, interactions render) ·
PERF-05 material cache across floor switches · PERF-06 loading state +
first paint. Also guards preserved behaviours: orbit drag/reset, labels,
resize.

Draw counts use a GL-level counter (see helpers.GL_COUNTER) because
renderer.info.render.calls does not include the shadow-map pass.
"""

from playwright.sync_api import sync_playwright

from helpers import (
    ARGS,
    URL,
    WRAP_RENDER,
    WRAP_RENDER_GL,
    GL_COUNTER,
    COUNT_RENDERS,
    LOADING_OBSERVER,
)

FLOORS = ["first", "second", "third", "ground"]


def run():
    from helpers import Check

    c = Check("PERF")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)

        # ---------- main page: fonts, boot, on-demand, shadows, cache ----------
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors, reqs = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: reqs.append(r.url))
        page.add_init_script(LOADING_OBSERVER)
        page.add_init_script(GL_COUNTER)
        page.goto(URL)
        page.wait_for_function("window.__mawar && window.__mawar.renderer")
        page.wait_for_timeout(800)

        c.ok(not errors, "boot: zero console/page errors", errors)

        fonts = [
            u for u in reqs if "fonts.googleapis.com" in u or "fonts.gstatic.com" in u
        ]
        c.ok(not fonts, "PERF-01: zero Google Fonts requests", fonts)

        loading = page.evaluate("() => window.__loading")
        c.ok(loading and loading["seen"], "PERF-06: loading state appears", loading)
        c.ok(
            loading
            and loading["removed"]
            and page.evaluate("() => document.getElementById('stageLoading') === null"),
            "PERF-06: loading state removed after the first frame",
            loading,
        )

        labels = page.evaluate("() => document.querySelectorAll('.room-label').length")
        c.ok(labels >= 6, "room labels rendered", labels)

        # PERF-04: idle renders nothing; interactions render
        page.evaluate(WRAP_RENDER_GL)
        page.wait_for_timeout(500)
        c.ok(page.evaluate(COUNT_RENDERS, 1500) <= 2, "PERF-04: idle renders ~0 frames")

        page.evaluate("() => document.getElementById('autoRotate').click()")
        page.wait_for_timeout(300)
        auto = page.evaluate(COUNT_RENDERS, 1000)
        c.ok(auto >= 8, "PERF-04: autoRotate renders continuously", auto)
        page.evaluate("() => document.getElementById('autoRotate').click()")
        page.wait_for_timeout(800)

        box = page.locator("#stage").bounding_box()
        pts = page.evaluate(
            """() => Array.from(document.querySelectorAll('.room-label'))
                   .filter((e) => e.style.display !== 'none')
                   .slice(0, 2)
                   .map((e) => ({ x: parseFloat(e.style.left), y: parseFloat(e.style.top) }))"""
        )
        n0 = page.evaluate("() => window.__renderCount")
        for pt in pts:
            page.mouse.move(box["x"] + pt["x"], box["y"] + pt["y"])
            page.wait_for_timeout(150)
        hover_renders = page.evaluate("(n) => window.__renderCount - n", n0)
        c.ok(hover_renders >= 1, "PERF-04: hover renders", hover_renders)

        # orbit drag moves the camera; Reset restores the initial view
        cam0 = page.evaluate(
            "() => [window.__mawar.camera.position.x, window.__mawar.camera.position.y, window.__mawar.camera.position.z]"
        )
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.down()
        for i in range(6):
            page.mouse.move(
                box["x"] + box["width"] * (0.5 + i * 0.03),
                box["y"] + box["height"] * 0.5,
            )
            page.wait_for_timeout(30)
        page.mouse.up()
        page.wait_for_timeout(200)
        cam1 = page.evaluate(
            "() => [window.__mawar.camera.position.x, window.__mawar.camera.position.y, window.__mawar.camera.position.z]"
        )
        c.ok(
            any(abs(a - b) > 0.5 for a, b in zip(cam0, cam1)),
            "orbit drag moves the camera",
            (cam0, cam1),
        )
        c.ok(
            page.evaluate(COUNT_RENDERS, 300) >= 1,
            "PERF-04: damping renders after drag",
        )

        page.evaluate("() => document.getElementById('zoomReset').click()")
        page.wait_for_timeout(500)
        cam2 = page.evaluate(
            "() => [window.__mawar.camera.position.x, window.__mawar.camera.position.y, window.__mawar.camera.position.z]"
        )
        # damping leaves an imperceptible residual (<0.1 units on a ~91-unit
        # orbit radius); pre-existing behaviour, not a regression
        c.ok(
            all(abs(a - b) < 0.5 for a, b in zip(cam2, [44, 62, 52])),
            "Reset returns the initial camera (within 0.5 units)",
            cam2,
        )

        # resize still renders and keeps labels (count around the action:
        # the render happens on the frames right after the resize event)
        n2 = page.evaluate("() => window.__renderCount")
        page.set_viewport_size({"width": 1000, "height": 700})
        page.wait_for_timeout(400)
        resize_renders = page.evaluate("(n) => window.__renderCount - n", n2)
        c.ok(resize_renders >= 1, "PERF-04: resize renders", resize_renders)
        page.set_viewport_size({"width": 1280, "height": 800})
        page.wait_for_timeout(400)

        # walk mode renders continuously; the FIRST real walk frame includes
        # the shadow pass (mode change invalidates the frozen map).
        # The sky texture's equirect->cube conversion renders six nested
        # 1-draw internal frames on the first walk frame, so real content
        # frames are the ones with >= 20 GL draws.
        # PERF-10 documented update: the shadow-pass draw count is lower in
        # the batched variants (merged wall casters), so assert the shadow
        # spike as a delta above the steady main-pass frames instead of a
        # fixed 200-draw threshold; the shadow lifecycle assertion is
        # equivalent/stronger (it also proves steady frames skip the pass).
        n3 = page.evaluate("() => window.__frameGL.length")
        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(300)
        walk_gl = page.evaluate("(n) => window.__frameGL.slice(n)", n3)
        real_walk = [f for f in walk_gl if f >= 20]
        steady_walk = min(real_walk[1:]) if len(real_walk) > 1 else 0
        c.ok(
            len(real_walk) >= 2 and real_walk[0] >= steady_walk + 40,
            "PERF-03: first walk frame re-renders the shadow map (+%d GL draws over steady)"
            % (real_walk[0] - steady_walk if real_walk else 0),
            walk_gl[:8],
        )
        c.ok(
            page.evaluate(COUNT_RENDERS, 500) >= 8, "PERF-04: walk renders continuously"
        )
        page.evaluate("() => window.__mawar.setMode('orbit')")
        page.wait_for_timeout(600)

        # PERF-03: shadow map frozen, invalidated on floor switch — the first
        # frame after a switch includes the shadow pass, later frames do not
        frozen = page.evaluate(
            "() => window.__mawar.renderer.shadowMap.autoUpdate === false"
        )
        c.ok(frozen, "PERF-03: shadowMap.autoUpdate is false")
        n1 = page.evaluate("() => window.__frameGL.length")
        page.evaluate("() => window.__mawar.selectFloor('first')")
        page.wait_for_timeout(600)
        page.evaluate("() => document.getElementById('autoRotate').click()")
        page.wait_for_timeout(400)
        page.evaluate("() => document.getElementById('autoRotate').click()")
        page.wait_for_timeout(500)
        gl_frames = page.evaluate("(n) => window.__frameGL.slice(n)", n1)
        c.ok(len(gl_frames) >= 1, "PERF-03: a frame is drawn after the switch")
        # PERF-10 documented update: batched variants reduce the shadow-pass
        # draw count, so assert the shadow spike relative to the steady
        # main-pass floor instead of the historical fixed 240-draw threshold.
        steady_orbit = min(gl_frames[1:]) if len(gl_frames) > 1 else 0
        c.ok(
            gl_frames and gl_frames[0] >= steady_orbit + 40,
            "PERF-03: first post-switch frame includes the shadow pass (+%d GL draws over steady)"
            % (gl_frames[0] - steady_orbit if gl_frames else 0),
            gl_frames[:3],
        )
        c.ok(
            gl_frames and all(f < gl_frames[0] - 30 for f in gl_frames[1:]),
            "PERF-03: later frames skip the shadow pass",
            gl_frames[:6],
        )

        # PERF-05: 20 floor switches — programs flat, no recompile hitch,
        # highlight state resets
        page.evaluate("() => window.__mawar.selectFloor('ground')")
        page.wait_for_timeout(500)
        before = page.evaluate(
            "() => (window.__mawar.renderer.info.programs || []).length"
        )
        gaps = []
        durs = []
        for i in range(20):
            fid = FLOORS[i % len(FLOORS)]
            info = page.evaluate(
                """(f) => {
                    const t0 = performance.now();
                    window.__mawar.selectFloor(f);
                    return { t0: t0, n: window.__renderCount };
                }""",
                fid,
            )
            page.wait_for_function(
                "(n) => window.__renderCount > n", arg=info["n"], timeout=5000
            )
            # first rendered frame after the switch: when it happened and
            # how long the render call itself took (in-page timings, so
            # Playwright polling latency and machine load do not distort)
            ft = page.evaluate(
                """(t) => {
                    const i = window.__frameTimes.findIndex((x) => x > t);
                    return i >= 0
                        ? { gap: window.__frameTimes[i] - t, dur: window.__frameDur[i] }
                        : null;
                }""",
                info["t0"],
            )
            if ft:
                gaps.append(ft["gap"])
                durs.append(ft["dur"])
        after = page.evaluate(
            "() => (window.__mawar.renderer.info.programs || []).length"
        )
        c.ok(
            abs(after - before) <= 1,
            "PERF-05: program count stays flat",
            (before, after),
        )
        med_dur = sorted(durs)[len(durs) // 2] if durs else None
        c.ok(
            med_dur is not None and med_dur < 35,
            "PERF-05: first frame after a switch stays cheap (median render %.1f ms)"
            % (med_dur or -1),
            [round(d, 1) for d in durs],
        )

        # highlight state must not leak across switches: hover a room, then
        # come back — every plate returns to the base opacity
        pt = pts[0]
        page.mouse.move(box["x"] + pt["x"], box["y"] + pt["y"])
        page.wait_for_timeout(300)
        page.evaluate("() => window.__mawar.selectFloor('first')")
        page.wait_for_timeout(300)
        page.evaluate("() => window.__mawar.selectFloor('ground')")
        page.wait_for_timeout(500)
        page.mouse.move(box["x"] + box["width"] * 0.95, box["y"] + box["height"] * 0.95)
        page.wait_for_timeout(300)
        reset_op = page.evaluate(
            """() => {
                const vals = [];
                window.__mawar.scene.traverse((o) => {
                    if (o.userData && o.userData.roomId && o.material && o.material.opacity !== undefined)
                        vals.push(o.material.opacity);
                });
                return { min: Math.min(...vals), max: Math.max(...vals) };
            }"""
        )
        # VIS-02 refinement (owner-selected Variant B): base Orbit plate
        # opacity is now 1.0 on the opaque path (supersedes 0.92); the
        # highlight-reset coverage is preserved.
        c.ok(
            abs(reset_op["max"] - 1.0) < 0.02,
            "PERF-05: plate opacities reset after re-switch (opaque Variant B default)",
            reset_op,
        )
        ctx.close()

        # ---------- fresh contexts: cold FCP ----------
        fcps = []
        for _ in range(3):
            ctx = b.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            page.goto(URL)
            page.wait_for_function("window.__mawar", timeout=20000)
            fcps.append(
                page.evaluate(
                    """() => {
                        const e = performance.getEntriesByType('paint').find((x) => x.name === 'first-contentful-paint');
                        return e ? Math.round(e.startTime) : null;
                    }"""
                )
            )
            ctx.close()
        good = [f for f in fcps if f is not None]
        c.ok(good and min(good) < 300, "PERF-06: cold FCP < 300 ms", fcps)
        b.close()
    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
