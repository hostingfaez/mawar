"""AUD-01 — Escape must close only the stair prompt, not walk mode.

Also guards the event-handler ordering: if the stair-prompt keydown handler
ever stops running BEFORE the walk-exit handler (registration order), this
test fails, because the walk-exit handler would then eject walk mode while
the prompt is still open.
"""

from playwright.sync_api import sync_playwright

from helpers import ARGS, URL


def run():
    from helpers import Check

    c = Check("AUD-01")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL)
        page.wait_for_function("window.__mawar && window.__mawar.renderer")
        page.wait_for_timeout(600)

        # walk mode, standing on a stair trigger -> prompt opens
        page.evaluate(
            """() => {
                window.__mawar.setMode('walk');
                const t = window.__mawar.walk.stairTriggers[0];
                window.__mawar.walk.spawn(t.up.x, t.up.z, 0, 0);
                return true;
            }"""
        )
        page.wait_for_timeout(600)
        state = page.evaluate(
            """() => ({
                shown: document.getElementById('stairPrompt').classList.contains('show'),
                mode: window.__mawar.mode(),
            })"""
        )
        c.ok(
            state["shown"] and state["mode"] == "walk",
            "prompt opens in walk mode",
            state,
        )

        # Esc closes ONLY the prompt
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        after = page.evaluate(
            """() => ({
                shown: document.getElementById('stairPrompt').classList.contains('show'),
                mode: window.__mawar.mode(),
                btn: document.getElementById('walkBtn').textContent,
            })"""
        )
        c.ok(
            (not after["shown"]) and after["mode"] == "walk",
            "Esc closes only the prompt (mode stays walk)",
            after,
        )
        c.ok(
            after["btn"] == "Exit walkthrough",
            "button still shows Exit walkthrough",
            after,
        )

        # Esc with no prompt exits walk mode
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        mode = page.evaluate("() => window.__mawar.mode()")
        c.ok(mode == "orbit", "Esc with no prompt exits walk mode", mode)

        # the Stay (cancel) button also keeps the mode
        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(400)
        page.evaluate(
            """() => {
                const t = window.__mawar.walk.stairTriggers[0];
                window.__mawar.walk.spawn(t.up.x, t.up.z, 0, 0);
                return true;
            }"""
        )
        page.wait_for_timeout(600)
        page.evaluate("() => document.getElementById('stairStay').click()")
        page.wait_for_timeout(300)
        no_state = page.evaluate(
            """() => ({
                shown: document.getElementById('stairPrompt').classList.contains('show'),
                mode: window.__mawar.mode(),
            })"""
        )
        c.ok(
            (not no_state["shown"]) and no_state["mode"] == "walk",
            "Stay button dismisses prompt, mode stays walk",
            no_state,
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
