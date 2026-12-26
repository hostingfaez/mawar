# Mawar regression tests

Automated Playwright (Python) regression suite for the Tier 0 + Tier 1 work
(audit IDs AUD-01/02/03/05, PERF-01..06). It drives the real site in Chrome
and asserts the acceptance criteria from the project's Obsidian handoff.

## Run

From the repo root:

```
py -3.11 tests\run_all.py
```

The runner starts `http.server` on `127.0.0.1:8177` itself if nothing is
serving there (the site does not work over `file://`). Exit code 0 = all
modules passed; any failed assertion is listed in the summary.

Requirements: Python 3.11, `pip install playwright`, and a Chrome channel
(`playwright install chrome` or an existing system Chrome).

## What each module covers

| Module                   | Guards                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `test_aud01_escape.py`   | Esc with the stair prompt open closes **only** the prompt (walk mode survives); Esc with no prompt exits walk; the No button behaves the same; the window-keydown handler ordering behind the fix (any reordering that reopens the bug fails the first assertion).                                                                                                                                                                                                                                                                                                                                         |
| `test_aud02_fallback.py` | With WebGL disabled: the fallback message is honest (no promise of room-panel data), clicking the stage throws no error, floor tabs still switch the stats bar.                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| `test_aud03_contrast.py` | Every `--faint` text group measures >= 4.5:1 against its effective background (WCAG 1.4.3), with and without a selected room.                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| `test_aud05_dialog.py`   | Hidden stair dialog is `inert` + `visibility:hidden`; open dialog is named (`aria-modal`, `aria-labelledby`), focus lands on "Yes", Tab wraps inside the dialog, closing restores inert.                                                                                                                                                                                                                                                                                                                                                                                                                   |
| `test_collision.py`      | Walls are solid everywhere (sampled away from doors); every declared doorway on all four floors is passable (both wall copies + the boundary); stair flights stay walkable (incl. the room-based stair-c); the walk near plane sits inside the 0.33 m collision radius (no wall clipping); the walker still moves with walls solid; only one grid remains (no CSS background grid, the 3D GridHelper is retained); no z-fighting at a close orbit view (epsilon-nudge frame diff — guards the recessed monitor screens and non-overlapping wall accent bands).                                             |
| `test_stairs.py`         | Stair prompt design (current floor in the title, blue "Go up to ...", neutral "Go down to ..." and "Stay on this floor", only valid destinations, primary focus); every core on every floor in both directions lands on flat, collision-free ground outside every trigger zone with held input cleared; deliberate re-entry re-opens the prompt; the ascent cap stops the climb at a near-plane-safe height while retreat stays free and the eye never passes the 2.7 m ceiling; ArrowUp answers the prompt; workstation monitors face their chairs (chair-side raycast first hit is the emissive screen). |
| `test_perf.py`           | PERF-01 zero font requests; PERF-04 idle renders ~0 while hover/drag/damping/autoRotate/walk/resize render; PERF-03 the shadow map is frozen and the first frame after a floor switch re-renders it (draw spike) while later frames skip it; PERF-05 20 floor switches keep the program count flat with a sane frame gap and reset highlight state; PERF-06 the loading state appears and is removed and cold FCP < 300 ms; orbit drag/Reset/labels preserved; zero console errors.                                                                                                                        |

Note: measurements such as frame gaps are smoke-level thresholds, not
benchmarks — the full before/after benchmark methodology and numbers live in
the Obsidian vault (`projects/Mawar/evidence/session03/`).

`tests/` is plain tooling; the deployed site does not reference it.
