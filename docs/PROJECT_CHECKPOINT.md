# Mawar Project Checkpoint

Lightweight, GitHub-readable project status. Kept consistent with the
project's private tracking notes; this file is the entry point for
assistants and contributors who have repository access only.

- **Project:** Blok Mawar 3D floor plan (ITT550) — static site, vanilla ES
  modules, vendored three.js r160, no build step.
- **Current phase / session:** Session 04A — **VIS-01 (neutral
  environment lighting + natural daylight sky + P-11 ceiling 0.82) and
  SHADOW-01 (shadow coverage optimisation) are implemented, automated
  tests passed (8/8 modules), committed and pushed** on
  `improve/room-details`; **owner manual acceptance is pending**.
  VIS-02 has **not** started. Session 03 (03a–03e) remains fully manually
  accepted; Sessions A/B remain research/design records.
- **Development branch:** `improve/room-details`
- **Workflow:** see [`AGENTS.md`](../AGENTS.md) (mandatory for every
  feature/session).

## Session 03 — completed, tested, committed, pushed, accepted

| Area                                       | Summary                                                                                                                                                                                                                                                                                                                                                                                                                |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Accessibility & interaction fixes          | Escape during the stair prompt closes only the prompt (handler-ordering fix); WebGL fallback honest message + crash guard; `--faint` text contrast ≥ 4.5:1; stair dialog inert/visibility/focus/Tab management; walk-mode near plane inside the collision radius.                                                                                                                                                      |
| Performance foundation                     | Google Fonts links removed; opaque single-pass wall materials + single-pass room volumes; frozen shadow map with scene-change invalidation; render-on-demand (idle ≈ 0 frames); session-long per-room material cache (no recompile hitches on floor switches); first-paint yield with a loading state. Cold FCP ~0.13–0.15 s (was ~0.29 s); orbit 477→253 draws, 9.6→2.9 ms/frame; floor-switch first frame ~82→14 ms. |
| Collision & rendering artifacts            | Walls solid (all 83 declared doorways passable on all four floors); furniture keep-outs for core doorways; office row partitions segmented around keep-outs; stair-c room flight walkable (FIX-02 completed); monitor screens and accent bands no longer coplanar (z-fighting eliminated, verified by epsilon frame diff).                                                                                             |
| Stair navigation & workstation orientation | Ascent cap + eye cap (camera never clips the 2.7 m ceiling or the steps; retreat always free); safe post-transition landings outside trigger zones with input clearing and deliberate re-entry; redesigned stair prompt (current floor in the title, ↑/↓ destination buttons, "Stay on this floor", only valid destinations, keyboard + Escape preserved); workstation monitors face their chairs.                     |
| Stair prompt arrow icons (Session 03e)     | Directional `↑` / `↓` icons on the stair-prompt destination buttons; "Stay on this floor" unchanged. Preserves colours, hierarchy, focus, Tab, arrows/Enter/Escape behaviour. Implemented, committed in `e46208e`, pushed, suite green, and **manually accepted by the project owner** (26 Dec 2026).                                                                                                                  |

### Automated tests

- Recorded on the committed state `06c1029` (not re-run during this
  docs-only handoff): `py -3.11 tests\run_all.py` — **7/7 modules pass**
  (`test_aud01_escape`, `test_aud02_fallback`, `test_aud03_contrast`,
  `test_aud05_dialog`, `test_collision`, `test_stairs`, `test_perf`).
- Coverage highlights: 83/83 doorways passable, 898 wall-collision
  samples, all stair cores × both directions × all floors, z-fighting
  epsilon guard, idle-render and draw-count performance assertions.
- Timing-sensitive perf assertions can flake under heavy machine load
  (they pass on an idle machine).

### Manual acceptance status

- Session 03a–03d (accessibility, performance, wall collision, doorway
  traversal, single grid, z-fighting, stair flows, prompts, monitors):
  **manually accepted** (owner, 26 Dec 2026).
- Session 03e stair-prompt arrow icons (MF-11): **manually accepted**
  (owner confirmed working, 26 Dec 2026).
- **Session 03 status: fully manually accepted** — implementation,
  automated tests, owner acceptance, commit and push are all recorded
  separately and consistently.

## Session A — ITT550 Network Data Reconciliation Audit (research complete)

Read-only audit, 26 Dec 2026; no network data or report files changed.
Full audit preserved in the private project reference notes.

- Latest 26 Dec 2026 report draft (81 pages) adopts
  the 7 Dec agreed baseline in its narrative but still carries stale
  procurement values: BoQ/Appendices 9/5, cost-cutting table and
  Figures 7/8 (5 Proxmox hosts, 485 drops, 32 TB NVR, ISE SNS-3615,
  stale switch/lab descriptions, two stale "34 AP" references).
- Site matches the report on drops (422), CCTV (24), PCs (300), labs,
  offices, closets and facilities. Site APs are **34 (8/9/8/9)** vs the
  report baseline **38 (12/8/10/8)** — every floor differs.
- `placeInfra` ignores `room.ap`/`room.cctv`, rendering 44 AP + 44 CCTV.
- Site gaps: VLAN 80/100 absent; legend "follows Section 4.1.1" claim
  stale/false for APs (content renumbered to §3.1.1 + Appendix 7/8);
  "10G/25G" riser copy overclaims; MDF UPS copied as singular.
- Report BoQ arithmetic recomputes correctly (RM4,735,500; 19 lines),
  but stale values remain; 7 Dec deltas would bring it to RM4,519,850.
  Missing calculations (PoE, oversubscription, optics, maintenance
  window), empty graded sections, placeholders and the 81-page count vs
  25-page limit are team/report-side work.
- Discrepancy register R-01…R-25, engineering calculations, source
  references, assumptions, limitations and owner gates are preserved in
  the private audit reference note.

## Session B — Architectural Realism Design Specification (design proposed only)

Design-only session, 26 Dec 2026 (labelled Session 05 in its original
report); strictly read-only. **No proposal is implemented, approved or
tested.** Full specification preserved in the private project reference
notes.

- **VIS-01:** PMREM environment lighting (tier-gated, light rebalance,
  per-material `envMapIntensity`); blocks on owner gate **P-3**.
- **VIS-02:** per-type procedural floor/wall/ceiling textures, per-plate
  UV rescale, mode-aware material state (`applyPlateState`), sRGB tags,
  anisotropy clamp, monitor/screen content (§E); costs ~21 ms one-time,
  0 ms/frame, no new map slots/programs.
- **Support/optional IDs:** SHADOW-01 (shadow ortho 84×60 m, folded into
  VIS-01); HUD-01 (single-source walk help, intro card, room chip,
  resume chip); CAM-01 (walk FOV 80, authored per-floor spawn poses,
  dip-to-dark transitions, subsumes LOOK-06 FOV remainder + FEEL-04
  mechanism); VIS-04 (door leaves, 3D signs, doorway accent light;
  rank 1); VIS-03 (perimeter glazing/mullions; rank 2); VIS-05 (desktop
  bloom + SMAA, P-4 blocks; recommend no AO; rank 3); EXT-01 (campus
  forecourt + always-on fog); FURN-01 (furniture dressing + `rubber`
  material fix); VIS-08 (exploded/stacked storeys, post-booth stretch).
- **Invariants/performance gates:** three.js r160 ceiling; no runtime
  shader recompiles; map slots always occupied; light count frozen;
  `scene.environment` never null↔set; `js/walk.js` three.js-free; no
  build step/npm/new runtime deps. Orbit ≤ 253 + 6 draws and
  ≤ 2.9 + 0.9 ms; walk ≤ 85 + 8 draws and ≤ 1.5 + 1.0 ms; idle 0;
  switch first-frame < 35 ms median; FCP < 300 ms.
- **Proposed sequence:** VIS-01 → VIS-02 (incl. §E screens) →
  HUD-01 + CAM-01 → VIS-04 → EXT-01/FURN-01 → VIS-03 → VIS-05 →
  VIS-08, subject to owner approval. Full VIS/HUD/CAM/FURN/EXT/SHADOW
  task IDs, visual directions, acceptance criteria and gates are in the
  private specification reference note.

## Session 04A — VIS-01 + SHADOW-01 (implemented, tested, committed, pushed; manual acceptance pending)

Implemented on branch `improve/room-details` from `6fb7dc4`; feature
commit **`7459fcc7f91344ebf198d900954c682d9dc893ba`** (pushed to
`origin/improve/room-details` and verified via `git ls-remote`). One
coherent feature commit because VIS-01 and SHADOW-01 share the same
`initGL` light/shadow setup and the same `tests/test_vis.py` module;
splitting would have created a commit whose shadow assertions fail
before the bounds change.

### Owner decisions applied (recorded for this session)

| Gate         | Approved decision                                                                                              | Status                                                                                                                                                      |
| ------------ | -------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P-3          | Neutral environment lighting for both Orbit and Walk (single shared neutral setup; no dual/sunset environment) | approved, implemented (PMREM RoomEnvironment on eligible hardware path)                                                                                     |
| Exterior sky | Natural daylight instead of sunset                                                                             | approved, implemented (procedural 1024×512 canvas, walk background only)                                                                                    |
| P-7          | Lightweight adaptive environment rendering                                                                     | approved, implemented in VIS-01 scope (software/unknown renderer skips PMREM and keeps baseline lighting; no full quality-tier package; no new 2D fallback) |
| P-11         | Ceiling emissive start at **0.82** (was 0.92)                                                                  | approved, implemented (ceiling slab 0.82; panels/slab geometry unchanged)                                                                                   |
| P-2          | Preserve 2.7 m storey height                                                                                   | confirmed, unchanged                                                                                                                                        |
| Sequence     | VIS-01 → owner manual acceptance → VIS-02 in a separate authorised session                                     | followed; VIS-02 not started                                                                                                                                |
| P-8          | Future VIS-02 sRGB changes require before/after owner visual acceptance                                        | still pending for VIS-02                                                                                                                                    |
| P-9 / P-O2   | Future VIS-02 must A/B existing 0.92 vs proposed opaque 1.0 floor plates; final choice pending                 | still pending for VIS-02                                                                                                                                    |
| P-9 / P-O4   | Preserve Orbit accent-band opacity 0.62 and existing murals                                                    | confirmed, unchanged                                                                                                                                        |

### Implemented changes

- **VIS-01 environment:** vendored r160 `RoomEnvironment.js` (copied
  byte-identical from the verified r160 evidence, `vendor/RoomEnvironment.js`),
  one neutral PMREM generated once in `setupEnvironment()` at init using
  `PMREMGenerator.fromScene`, temporary `RoomEnvironment` + generator
  disposed afterwards, PMREM target kept session-long. `scene.environment`
  is never un-set/regenerated during mode or floor switching. Orbit
  background stays null; walk background is the separate daylight sky
  texture.
- **Eligibility (P-7):** `WEBGL_debug_renderer_info` renderer string checked
  once at init. Hardware + WebGL2 → eligible; confirmed software
  (SwiftShader/llvmpipe/…) → skip PMREM; unavailable/unrecognised
  identification → conservative skip; PMREM failure → caught, disposed,
  falls back to no-env lighting. No-environment path keeps the previous
  verified light levels (hemi 0.85, ambient 0.18, key 1.35, walkLight 2.1,
  exposure 1.02); env path uses hemi 0.55, ambient 0.10, key 1.35,
  walkLight 1.9, exposure 1.02. Light count fixed at 6.
- **Materials:** restrained per-material `envMapIntensity` (r160 property):
  walls 0.55, plates 0.35, slab 0.4, ceiling 0.3/panel 0.4/trim 0.3,
  furniture table in `MAT_DEFS` (metal 1.1, glass 1.0, rack/rackfac 1.0,
  bezel 0.9, emissives 0.4, matte 0.3, stair 0.35, sign 0.5).
- **Daylight sky:** procedural equirect canvas rewritten to soft daylight
  blue zenith → pale hazy horizon → muted ground haze, restrained high sun
  glow, deterministic neutral-white clouds; outdoor ground/skyline colours
  moved to daylight neutrals; exterior geometry unchanged (620 m ground
  plane, 26 skyline blocks).
- **P-11:** ceiling slab `emissiveIntensity` 0.92 → 0.82; placement,
  dimensions and 21 recessed panels unchanged.
- **Warm-up:** `warmUpRenderer()` after `buildFloor()` under the loading
  state compiles scene materials and renders both walk presentation
  (ceiling/outdoor/sky) and orbit presentation before `animate()`, so the
  baseline's first-walk shader compile is moved to init (programs 13 from
  start, flat across 3 mode cycles and 20 floor switches).
- **SHADOW-01:** measured light-space extents of the 70×35 m building,
  slab and 2 m ground ring are 79.91 × 65.82 m (slab+walls 74.29 ×
  63.25 m). The historical proposed 84×60 m box is **insufficient**
  (height 60 < 63.25). Implemented smallest safe box **82 × 69 m**
  (`left -41, right 41, top 34.5, bottom -34.5`), giving ≥1 m margin
  around footprint + slab + 2 m ring. Retained 2048 map, bias −0.0007,
  normalBias 0.022, near 1 / far 260, `shadowMap.autoUpdate = false` and
  scene-change invalidation. Texel size improved from 5.66 cm to
  4.00 cm (X) / 3.37 cm (Y); coverage area 13,456 → 5,658 m² (−58%).

### Automated verification

- **Original 7 modules still green** (`test_aud01_escape`,
  `test_aud02_fallback`, `test_aud03_contrast`, `test_aud05_dialog`,
  `test_collision`, `test_stairs`, `test_perf`).
- **New `tests/test_vis.py`** registered in `tests/run_all.py`
  (51 assertions, all pass): PMREM present once on eligible path; real
  SwiftShader renderer skips PMREM with baseline lighting; simulated
  unavailable-identification skip; 3 mode cycles + 20 floor switches keep
  programs (13) and environment texture UUID flat; idle ~0; shadow map
  frozen + invalidation works; daylight sky / clean orbit background;
  ceiling 0.82 + unchanged placement; envMapIntensity values; 82×69 m
  light-space coverage margins; Genuine WebGL-off fallback intact.
- **Full suite on final committed code: 8/8 modules passed**
  (`py -3.11 tests\run_all.py`).
- **Hardware eligibility:** real SwiftShader branch validated in
  headless Chrome (`--use-angle=swiftshader`); unavailable-identification
  branch validated deterministically (simulated renderer probe, not a
  hardware benchmark).

### Performance evidence (controlled interleaved A/B, same machine)

Machine: Windows, AMD Radeon(TM) Graphics iGPU (ANGLE D3D11, WebGL2),
12 logical cores, 32 GB, Chrome 159 headless; measurement canvas
810×512 @ DPR 1; screenshots 1280×800 @ DPR 1. Baseline = detached
worktree at `6fb7dc4`, alternated with the after tree under the same
machine load (shared machine had concurrent user Chrome activity).

| Metric                                     |                                    Baseline |    After |     Budget | Result                                                                                |
| ------------------------------------------ | ------------------------------------------: | -------: | ---------: | ------------------------------------------------------------------------------------- |
| Orbit draws/frame                          |                                         253 |      253 |      ≤ 259 | met                                                                                   |
| Walk draws/frame                           |                                          85 |       85 |       ≤ 93 | met                                                                                   |
| Orbit frame p50                            |                                      3.1 ms |   3.5 ms |   ≤ 3.8 ms | met (+0.4 ms env cost)                                                                |
| Orbit frame p95                            |                                      3.6 ms |   4.1 ms | (reported) | +0.5 ms, still far below 16.7 ms 60 fps                                               |
| Walk frame p50                             |                                      1.8 ms |   1.4 ms |   ≤ 2.5 ms | met                                                                                   |
| Walk frame p95                             |                                      2.1 ms |   1.9 ms | (reported) | met                                                                                   |
| Floor-switch first-frame median            |                                    13.85 ms | 13.45 ms |    < 35 ms | met                                                                                   |
| Cold FCP median                            |                                      160 ms |   168 ms |   < 300 ms | met                                                                                   |
| Time to interaction-ready (median)         |                                      749 ms |   818 ms |       info | +~70 ms (PMREM init 92–134 ms clean loads; 300–335 ms in cold/instrumented test runs) |
| Settled idle Orbit renders / 2 s           |                                           0 |        0 |         ~0 | met                                                                                   |
| Shader programs (steady, after first walk) |                                          13 |       13 |     stable | met (after warms up to 13 at init; baseline compiles 1 on first walk)                 |
| Shadow invalidation                        | first switch frame ~263 GL draws, later 170 |     same |     frozen | met                                                                                   |

Visual: side-by-side evidence preserved privately; walk-mode mean
luminance rose ~15–20% with essentially unchanged highlight clipping
(walk clipping ~0.3–0.5% before/after; ceiling panel view 0.47% both).
Ceiling 0.82 shows no visible clipping in the captured representative
views. Owner visual acceptance is still required.

### Pending

- **Owner manual acceptance of VIS-01 + SHADOW-01 is PENDING**
  (Manual Testing Checklist VIS01-M01..M16 delivered in session report;
  do not mark PASS without owner confirmation).
- **VIS-02 must not start until VIS-01 manual acceptance**; it remains
  the next authorised session, including the P-8 sRGB eyeball and P-O2
  0.92 vs 1.0 floor-plate A/B comparison, preserving P-O4 accent bands
  0.62 and murals.

## Owner decision — P-1 / NET-01 (AP baseline approved)

- **Approved AP baseline: 38 APs** — Ground Floor **12**, First Floor
  **8**, Second Floor **10**, Third Floor **8**.
- Exact room-level allocations must still be reconciled against the
  report and confirmed where ambiguous. **Do not fabricate missing
  allocations** (the report has no per-room AP basis for G/F1/F2; F3 is
  reported as 2/2/2/2 + IDF 0 and still needs confirmation).
- This decision approves the baseline only. **No network data changed in
  this consolidation; NET-01 remains gated on room-level reconciliation
  and confirmation** before implementation.

## Pending features and decision gates

- **P-2 (= VIS-07):** storey height 2.7 m vs realistic 3.5–4.5 m — keep
  2.7 m for the booth (owner gate; unchanged).
- **P-3 (= VIS-01):** **RESOLVED by owner (Session 04A): neutral
  environment lighting only for both Orbit and Walk** (single shared
  setup) + natural daylight sky; implemented in `7459fcc`.
- **P-7:** **owner approved lightweight adaptive environment rendering**
  for VIS-01 scope; implemented (software/unknown renderer skips PMREM,
  baseline lighting kept). Full quality-tier package (PERF-09) still
  not implemented.
- **P-11:** **owner approved ceiling emissive start 0.82**; implemented
  (ceiling slab 0.82). Owner visual acceptance pending with VIS-01.
- **P-4 (= VIS-05):** AO scope in post stack — recommendation: no AO
  (bloom + SMAA only). **Blocks VIS-05.**
- **P-1 residual (NET-01):** room-level AP allocations for G/F1/F2
  (and confirmation of F3 2/2/2/2 + IDF 0); report-side 38-vs-41
  question remains a team decision.
- **Session B gates:** VIS-02 sRGB delta owner eyeball (P-8, pending);
  P-O2 orbit plate opacity 0.92 vs 1.0 A/B (P-9, pending) with P-O4
  accent bands 0.62 + murals preserved (confirmed); HUD/CAM choices
  (P-10); VIS-04 vision panel `depthWrite:false` render-order gate;
  VIS-05 bloom emissive intensities gate (P-12). Ceiling emissive gate
  P-11 is resolved at the owner-approved 0.82 starting value.
- **Other open decisions:** P-5 keyboard/SR room selection scope;
  P-6 independent ui-ux visual pass (cancelled earlier); P-7 quality
  tiers / SwiftShader fallback; report/team decisions D-2 (38 vs 41),
  D-3 (BoQ corrections), D-4 (page-limit/deadline strategy), D-5
  (generator wording), D-6 (25G riser wording / maintenance window).
- **Pending feature implementation:** VIS-01 + SHADOW-01 are implemented
  and automatically verified (`7459fcc`), **pending owner manual
  acceptance**; VIS-02 is next only after that acceptance (sRGB eyeball
  P-8, floor-plate opacity A/B P-9 pending). Tier 2 NET-01..NET-06 remain
  unimplemented; the remaining architectural realism VIS/HUD/CAM/FURN/EXT
  proposals remain unimplemented; optional backlog (NET-04/05/07,
  VIS-03/04/05/08, PERF-07..09, AUD-04/06..08, WALK-02..04,
  FEEL-01..03, HARD-02/03) unchanged.

## Known issues & limitations

- Stair flights end 0.34 m below the next slab (flight top 2.34 m vs
  2.7 m floor-to-floor). The symptom is masked behaviourally (ascent cap
  - prompt-based storey change); the geometric re-baseline (FIX-01) is
    deliberately owner-gated under P-2/VIS-07.
- Network data untouched: site still has 34 APs (8/9/8/9), `placeInfra`
  still renders 44 AP + 44 CCTV, VLAN 80/100 absent, legend/uplink/UPS
  copy issues remain — follow-through gated on P-1 room-level
  reconciliation / approval for NET-02/03/06.
- Report-side stale procurement/structure and documentation gaps remain
  the team's work (not site scope).
- `#panelClose` is hidden on desktop viewports (mouse-only panel close)
  — pre-existing, low priority.
- Performance numbers are machine-relative; ratios are the meaningful
  figures (evidence is held in the private tracking notes).
- Session B's design spec references the historical `494dcd8` +
  concurrent Session 04 snapshot observed during its session; current
  committed state is Session 03 close-out on `improve/room-details`.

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
- AP baseline approved at 38 (12/8/10/8); room-level allocations must be
  reconciled and confirmed, never fabricated.
- Design identity: flat white/blue — extend, never re-theme. Realism is
  dressing on the approved layout, not new dimensions/data.

## Commit references

- Session 03 was committed as five logical commits on
  `improve/room-details`: `649f245` → `201b933` → `cc87bc9` →
  `e46208e` → `06c1029`; remote verified at `06c1029`.
- This handoff checkpoint update is a documentation-only commit on
  `improve/room-details` (see `git log` for its hash; the final pushed
  hash is recorded in the private tracking notes). Documentation-only:
  no application source, tests, data or report files changed.
- **Session 04A feature commit:** `7459fcc7f91344ebf198d900954c682d9dc893ba`
  (`feat(render): add VIS-01 neutral environment lighting and SHADOW-01
shadow coverage`) — pushed to `origin/improve/room-details`, remote
  verified via `git ls-remote`. The following documentation checkpoint
  commit's own hash is recorded in the private tracking notes.

## Next planned session

- **Immediate next action:** **owner manual acceptance of VIS-01 +
  SHADOW-01** (Manual Testing Checklist VIS01-M01..M16). Do not mark PASS
  without owner confirmation.
- **After VIS-01 manual acceptance:** begin **VIS-02** in a separate
  authorised session (procedural floor/wall/ceiling textures, world-scale
  UVs, sRGB correction — with controlled before/after owner eyeball P-8 —
  monitor/NOC screen content, `applyPlateState` architecture, and a
  controlled reversible A/B of existing 0.92 vs proposed opaque 1.0 orbit
  floor plates per P-9/P-O2; preserve accent bands 0.62 and murals per
  P-O4; do not assume Option B is accepted). VIS-02 must not start before
  VIS-01 manual acceptance.
- **Keep NET-01 gated** until the team confirms exact room-level AP
  allocations; do not fabricate splits or start NET-02/03/06 without a
  separate approved task.
- Do **not** start VIS-03/04/05/08, HUD/CAM/FURN/EXT or other features,
  merge into `main` or deploy without owner approval.

## Resuming development

1. Read `AGENTS.md` (workflow) and this checkpoint.
2. `git fetch origin && git status` — confirm branch state on
   `improve/room-details`.
3. Serve locally (`py -3.11 -m http.server 8177 --bind 127.0.0.1`) and
   run `py -3.11 tests\run_all.py` — expect 8/8 (including `test_vis`).
4. Check owner manual acceptance status for VIS-01 + SHADOW-01 before
   starting VIS-02; confirm the remaining gates (P-8/P-9 for VIS-02,
   P-4 for VIS-05, P-2, NET-01 room-level allocations) before new scope.
