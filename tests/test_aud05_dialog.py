"""AUD-05 — hidden stair dialog is inert; open dialog owns focus and Tab."""

from playwright.sync_api import sync_playwright

from helpers import ARGS, URL


def run():
    from helpers import Check

    c = Check("AUD-05")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL)
        page.wait_for_function("window.__mawar && window.__mawar.renderer")
        page.wait_for_timeout(500)

        # hidden state: inert + visibility hidden -> out of tab order
        hidden = page.evaluate(
            """() => {
                const el = document.getElementById('stairPrompt');
                return {
                    inert: el.inert === true,
                    visibility: getComputedStyle(el).visibility,
                    ariaModal: el.getAttribute('aria-modal'),
                    labelledby: el.getAttribute('aria-labelledby'),
                };
            }"""
        )
        c.ok(hidden["inert"], "hidden dialog is inert", hidden)
        c.ok(
            hidden["visibility"] == "hidden",
            "hidden dialog is visibility:hidden",
            hidden,
        )
        c.ok(hidden["ariaModal"] == "true", "dialog has aria-modal", hidden)
        c.ok(
            hidden["labelledby"] == "stairTitle",
            "dialog is named via aria-labelledby",
            hidden,
        )

        # open the prompt from walk mode — with a KNOWN focused element so
        # the focus-restore path is observable (otherwise activeElement is
        # <body> and a restore regression would pass trivially)
        page.evaluate("() => document.getElementById('walkBtn').focus()")
        page.evaluate(
            """() => {
                window.__mawar.setMode('walk');
                const t = window.__mawar.walk.stairTriggers[0];
                window.__mawar.walk.spawn(t.up.x, t.up.z, 0, 0);
                return true;
            }"""
        )
        page.wait_for_timeout(600)
        shown = page.evaluate(
            """() => {
                const el = document.getElementById('stairPrompt');
                return {
                    shown: el.classList.contains('show'),
                    inert: el.inert === true,
                    visibility: getComputedStyle(el).visibility,
                    focused: document.activeElement && document.activeElement.id,
                };
            }"""
        )
        c.ok(
            shown["shown"] and not shown["inert"],
            "open dialog is shown and not inert",
            shown,
        )
        c.ok(shown["visibility"] == "visible", "open dialog is visible", shown)
        c.ok(
            shown["focused"] == "stairUp",
            "focus lands on the primary (up) button",
            shown,
        )

        # Tab cycles inside the dialog only
        focus_ids = []
        for _ in range(4):
            page.keyboard.press("Tab")
            page.wait_for_timeout(60)
            focus_ids.append(
                page.evaluate(
                    "() => document.activeElement && document.activeElement.id"
                )
            )
        inside = all(f in ("stairUp", "stairDown", "stairStay") for f in focus_ids)
        c.ok(inside, "Tab stays inside the dialog", focus_ids)

        # focus returns to the pre-dialog element on close
        page.evaluate("() => document.getElementById('stairStay').click()")
        page.wait_for_timeout(300)
        closed = page.evaluate(
            """() => {
                const el = document.getElementById('stairPrompt');
                return { shown: el.classList.contains('show'), inert: el.inert === true,
                         focused: document.activeElement && document.activeElement.id };
            }"""
        )
        c.ok(
            not closed["shown"] and closed["inert"],
            "closed dialog returns to inert",
            closed,
        )
        c.ok(
            closed["focused"] == "walkBtn",
            "focus returns to the pre-dialog element",
            closed,
        )

        # ground-floor edge: "go down" has no valid destination, so the down
        # button is hidden; focus stays on the first visible button and Tab
        # never reaches the hidden one
        page.evaluate(
            """() => {
                const t = window.__mawar.walk.stairTriggers[0];
                window.__mawar.walk.spawn(t.down.x, t.down.z, 0, 0);
                return true;
            }"""
        )
        page.wait_for_timeout(600)
        down_state = page.evaluate(
            """() => {
                const el = document.getElementById('stairPrompt');
                return {
                    shown: el.classList.contains('show'),
                    upShown: document.getElementById('stairUp').style.display !== 'none',
                    downShown: document.getElementById('stairDown').style.display !== 'none',
                    focused: document.activeElement && document.activeElement.id,
                };
            }"""
        )
        c.ok(
            down_state["shown"]
            and down_state["upShown"]
            and not down_state["downShown"],
            "ground-floor prompt hides the invalid down destination",
            down_state,
        )
        c.ok(
            down_state["focused"] in ("stairUp", "stairStay"),
            "focus lands on a visible button when down is hidden",
            down_state,
        )
        focus_ids2 = []
        for _ in range(4):
            page.keyboard.press("Tab")
            page.wait_for_timeout(60)
            focus_ids2.append(
                page.evaluate(
                    "() => document.activeElement && document.activeElement.id"
                )
            )
        c.ok(
            "stairDown" not in focus_ids2
            and all(f in ("stairUp", "stairStay") for f in focus_ids2),
            "Tab skips the hidden down button",
            focus_ids2,
        )
        page.evaluate("() => document.getElementById('stairStay').click()")
        page.wait_for_timeout(300)
        c.ok(not errors, "no console/page errors", errors)
        ctx.close()
        b.close()
    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
