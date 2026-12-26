"""AUD-03 — --faint text contrast: every usage group >= 4.5:1 (WCAG 1.4.3)."""

from playwright.sync_api import sync_playwright

from helpers import ARGS, CONTRAST_JS, URL


def run():
    from helpers import Check

    c = Check("AUD-03")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        page.goto(URL)
        page.wait_for_function("window.__mawar && window.__mawar.renderer")
        page.wait_for_timeout(400)

        rows = page.evaluate(CONTRAST_JS)
        c.ok(len(rows) >= 6, "measured at least 6 faint-text groups", len(rows))
        worst = min((r["ratio"] for r in rows), default=0)
        for r in rows:
            print("    %-45s %.2f:1" % (r["sel"], r["ratio"]))
        c.ok(worst >= 4.5, "worst contrast >= 4.5:1 (got %.2f)" % worst)

        # .metric / .spec groups only exist once a room is selected:
        # walk mode auto-selects the room the walker stands in
        page.evaluate("() => window.__mawar.setMode('walk')")
        page.wait_for_timeout(800)
        rows2 = page.evaluate(CONTRAST_JS)
        worst2 = min((r["ratio"] for r in rows2), default=0)
        c.ok(len(rows2) >= 10, "all 9 groups present with a room selected", len(rows2))
        c.ok(
            worst2 >= 4.5,
            "worst contrast with room selected >= 4.5:1 (got %.2f)" % worst2,
        )
        ctx.close()
        b.close()
    return c


if __name__ == "__main__":
    import sys

    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    run()
    sys.exit(0)
