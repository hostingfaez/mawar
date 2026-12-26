# Mawar Project Checkpoint

Lightweight, GitHub-readable project status. Kept consistent with the
project's private tracking notes; this file is the entry point for
assistants and contributors who have repository access only.

- **Project:** Blok Mawar 3D floor plan (ITT550) — static site, vanilla ES
  modules, vendored three.js r160, no build step.
- **Current phase / session:** Correctness & performance foundation —
  Session 03 (03a–03e) complete, pending final visual acceptance.
- **Development branch:** `improve/room-details`
- **Workflow:** see [`AGENTS.md`](../AGENTS.md) (mandatory for every
  feature/session).

## Completed features (Session 03)

| Area                                       | Summary                                                                                                                                                                                                                                                                                                                                                                                                                |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Accessibility & interaction fixes          | Escape during the stair prompt closes only the prompt (handler-ordering fix); WebGL fallback honest message + crash guard; `--faint` text contrast ≥ 4.5:1; stair dialog inert/visibility/focus/Tab management; walk-mode near plane inside the collision radius.                                                                                                                                                      |
| Performance foundation                     | Google Fonts links removed; opaque single-pass wall materials + single-pass room volumes; frozen shadow map with scene-change invalidation; render-on-demand (idle ≈ 0 frames); session-long per-room material cache (no recompile hitches on floor switches); first-paint yield with a loading state. Cold FCP ~0.13–0.15 s (was ~0.29 s); orbit 477→253 draws, 9.6→2.9 ms/frame; floor-switch first frame ~82→14 ms. |
| Collision & rendering artifacts            | Walls solid (all 83 declared doorways passable on all four floors); furniture keep-outs for core doorways; office row partitions segmented around keep-outs; stair-c room flight walkable (FIX-02 completed); monitor screens and accent bands no longer coplanar (z-fighting eliminated, verified by epsilon frame diff).                                                                                             |
| Stair navigation & workstation orientation | Ascent cap + eye cap (camera never clips the 2.7 m ceiling or the steps; retreat always free); safe post-transition landings outside trigger zones with input clearing and deliberate re-entry; redesigned stair prompt (current floor in the title, ↑/↓ destination buttons, "Stay on this floor", only valid destinations, keyboard + Escape preserved); workstation monitors face their chairs.                     |

## Automated tests

- Suite: `py -3.11 tests\run_all.py` — **7/7 modules pass**
  (`test_aud01_escape`, `test_aud02_fallback`, `test_aud03_contrast`,
  `test_aud05_dialog`, `test_collision`, `test_stairs`, `test_perf`).
- Coverage highlights: 83/83 doorways passable, 898 wall-collision
  samples, all stair cores × both directions × all floors, z-fighting
  epsilon guard, idle-render and draw-count performance assertions.

## Manual acceptance status

- Wall collision, doorway traversal, single grid, z-fighting: **manually
  accepted** (owner, 26 Dec 2026).
- Session 03d stair flows (climb cap, landings, prompt, monitors): **manually
  accepted** (owner, latest retest).
- Session 03e arrow icons on the stair prompt: **pending manual
  acceptance** (implemented, suite green, screenshots captured).

## Known issues & limitations

- Stair flights end 0.34 m below the next slab (flight top 2.34 m vs
  2.7 m floor-to-floor). The symptom is masked behaviourally (ascent cap +
  prompt-based storey change); the geometric re-baseline is deliberately
  owner-gated and out of scope.
- `#panelClose` is hidden on desktop viewports (mouse-only panel close) —
  pre-existing, low priority.
- Performance numbers are machine-relative; ratios are the meaningful
  figures (see the evidence under the private tracking notes).

## Architecture decisions (short list)

- Walls: opaque `DoubleSide` shared material (out of the transparent
  two-pass path; walkable from both sides).
- Render loop: on-demand via `needsRender` + OrbitControls `change`
  events; walk mode renders continuously.
- Stairs: trigger zones + prompt-based storey transitions; the walker
  never free-climbs past a near-plane-safe height (`maxGround`), the eye
  is capped under the ceiling (`eyeCap`).
- Storey height and room layouts are approved constants — not to be
  changed without an explicit owner decision.
- Network data (AP counts etc.) deliberately untouched this session;
  realignment is gated on a team decision.

## Commit references

Session 03 was committed as five logical commits on
`improve/room-details` (walkthrough/accessibility fixes, performance
foundation, collision/rendering fixes, stair navigation & monitor
orientation, and this documentation). See `git log` on the branch for
the exact hashes; this checkpoint ships with the documentation commit
and therefore references the preceding implementation commits.

## Next planned session

- Session 04 (not started): owner-gated. Likely Tier 2 "network showcase"
  (NET-01 data alignment decision with the team first), plus the arrow
  acceptance. Do **not** start Tier 2 or merge/deploy without owner
  approval.

## Resuming development

1. Read `AGENTS.md` (workflow) and this checkpoint.
2. `git fetch origin && git status` — confirm the branch state.
3. Serve locally (`py -3.11 -m http.server 8177 --bind 127.0.0.1`) and
   run `py -3.11 tests\run_all.py` — expect 7/7.
4. Confirm the pending manual acceptance items with the owner before
   starting new scope.
