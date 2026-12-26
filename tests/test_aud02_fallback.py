"""AUD-02 — WebGL fallback: no crash, honest message, tabs still switch."""

from playwright.sync_api import sync_playwright

from helpers import ARGS_NOGL, URL


def run():
    from helpers import Check

    c = Check("AUD-02")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS_NOGL)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL)
        page.wait_for_selector(".stage-fallback", timeout=15000)

        msg = page.evaluate("() => document.querySelector('.stage-fallback').innerText")
        c.ok(
            "stats bar" in msg,
            "message mentions what still works (stats bar)",
            repr(msg),
        )
        c.ok(
            "room details panel" not in msg,
            "message does not promise unavailable panel data",
            repr(msg),
        )

        page.click("#stage", position={"x": 400, "y": 250})
        page.wait_for_timeout(300)
        c.ok(not errors, "clicking the stage logs no page errors", errors)

        stats_before = page.evaluate(
            "() => document.getElementById('statsBar').innerText.replace(/\\s+/g, ' ')"
        )
        page.click("button.floor-tab:nth-child(3)")
        page.wait_for_timeout(300)
        stats_after = page.evaluate(
            "() => document.getElementById('statsBar').innerText.replace(/\\s+/g, ' ')"
        )
        sel = page.evaluate(
            "() => document.querySelector(\"button.floor-tab[aria-selected='true']\").innerText"
        )
        c.ok(stats_before != stats_after, "floor tabs still switch the stats bar")
        c.ok("Second" in sel, "selected tab updates", sel)
        ctx.close()
        b.close()
    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
