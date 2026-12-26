# Mawar Project Checkpoint

Lightweight, GitHub-readable project status. Kept consistent with the
project's private tracking notes; this file is the entry point for
assistants and contributors who have repository access only.

- **Project:** Blok Mawar 3D floor plan (ITT550) — static site, vanilla ES
  modules, vendored three.js r160, no build step.
- **Current phase / session:** Consolidated handoff after Session 03 —
  Session 03 (03a–03e) is **fully manually accepted**; Session A
  (network reconciliation audit) and Session B (architectural realism
  design specification) are **research/design complete only**. No new
  features implemented in the handoff.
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
- **P-3 (= VIS-01):** environment mood — dual (neutral orbit + sunset
  walk), neutral only, or sunset only. Recommendation: Option 1a dual.
  **Blocks VIS-01.**
- **P-4 (= VIS-05):** AO scope in post stack — recommendation: no AO
  (bloom + SMAA only). **Blocks VIS-05.**
- **P-1 residual (NET-01):** room-level AP allocations for G/F1/F2
  (and confirmation of F3 2/2/2/2 + IDF 0); report-side 38-vs-41
  question remains a team decision.
- **Session B gates:** VIS-02 sRGB delta owner eyeball; P-O2 orbit plate
  opacity / P-O4 accent-band restraint (A/B defaults: adopt P-O2, keep
  bands 0.62); HUD/CAM choices (badge "· 3D" drop in walk, four authored
  spawn poses, dip-to-dark as FEEL-04 mechanism); ceiling emissive
  0.30 (with env) vs 0.55 (without), together with P-3; VIS-04 vision
  panel `depthWrite:false` render-order gate; VIS-05 bloom emissive
  intensities gate.
- **Other open decisions:** P-5 keyboard/SR room selection scope;
  P-6 independent ui-ux visual pass (cancelled earlier); P-7 quality
  tiers / SwiftShader fallback; report/team decisions D-2 (38 vs 41),
  D-3 (BoQ corrections), D-4 (page-limit/deadline strategy), D-5
  (generator wording), D-6 (25G riser wording / maintenance window).
- **Pending feature implementation:** Tier 2 NET-01..NET-06 remain
  unimplemented; architectural realism VIS/HUD/CAM/FURN/EXT/SHADOW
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

## Next planned session

- **Recommended next phase:** architectural realism (Session B), starting
  with **VIS-01 and VIS-02**, **subject to owner approval** and the
  P-3 environment-mood decision (P-4 if VIS-05 is scheduled).
- **Keep NET-01 gated** until the team confirms exact room-level AP
  allocations; do not fabricate splits or start NET-02/03/06 without a
  separate approved task.
- Do **not** start implementation, merge into `main` or deploy without
  owner approval.

## Resuming development

1. Read `AGENTS.md` (workflow) and this checkpoint.
2. `git fetch origin && git status` — confirm branch state on
   `improve/room-details`.
3. Serve locally (`py -3.11 -m http.server 8177 --bind 127.0.0.1`) and
   run `py -3.11 tests\run_all.py` — expect 7/7.
4. Confirm the owner's decision gates (P-3 for VIS-01; P-2/P-4 and the
   Session B gates as relevant) before starting new scope.
