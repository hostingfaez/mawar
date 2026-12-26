"""Shared helpers for the Mawar regression suite (Python + Playwright).

Run via:  py -3.11 tests\run_all.py   (from the repo root)

The suite drives the real site served from the repo root
(http://127.0.0.1:8177/) and asserts the Tier 0 + Tier 1 acceptance
criteria from the project vault (AUD-01/02/03/05, PERF-01..06).
"""

import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "http://127.0.0.1:8177/"
ARGS = [
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
]
ARGS_NOGL = ARGS + ["--disable-webgl", "--disable-webgl2"]

# JS: wrap renderer.render to count frames and capture per-frame draw calls
WRAP_RENDER = """() => {
  const r = window.__mawar.renderer;
  if (r.__wrapped) return false;
  const orig = r.render.bind(r);
  window.__renderCount = 0;
  window.__frameCalls = [];
  r.__wrapped = true;
  r.render = function (s, c) {
    const n = orig(s, c);
    window.__renderCount++;
    window.__frameCalls.push(r.info.render.calls);
    return n;
  };
  return true;
}"""

COUNT_RENDERS = """(ms) => new Promise((resolve) => {
  const n0 = window.__renderCount;
  setTimeout(() => resolve(window.__renderCount - n0), ms);
})"""

# JS: WCAG contrast for every element matching the selectors, against the
# effective (walk-up) background color
CONTRAST_JS = """() => {
  function parse(rgb) {
    const m = rgb.match(/rgba?\\s*\\(\\s*(\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\s*\\)/);
    if (!m) return null;
    if (m[4] !== undefined && parseFloat(m[4]) === 0) return null;
    return [parseInt(m[1], 10), parseInt(m[2], 10), parseInt(m[3], 10)];
  }
  function lum(c) {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  }
  function ratio(fg, bg) {
    return (Math.max(lum(fg), lum(bg)) + 0.05) / (Math.min(lum(fg), lum(bg)) + 0.05);
  }
  function effectiveBg(el) {
    let node = el;
    while (node && node !== document.documentElement) {
      const c = parse(getComputedStyle(node).backgroundColor);
      if (c) return c;
      node = node.parentElement;
    }
    return [255, 255, 255];
  }
  const sels = [
    ".fact span",
    ".floor-tab:not([aria-selected='true']) .num",
    ".stat .k",
    ".metric .k",
    ".metric .v.na",
    ".spec .k",
    ".legend h3",
    ".legend-note",
    ".site-footer",
  ];
  const out = [];
  sels.forEach((sel) => {
    document.querySelectorAll(sel).forEach((el) => {
      const fg = parse(getComputedStyle(el).color);
      if (!fg) return;
      const bg = effectiveBg(el);
      out.push({ sel: sel, ratio: +ratio(fg, bg).toFixed(2) });
    });
  });
  return out;
}"""

# JS: record whether the PERF-06 loading element ever appeared / was removed
LOADING_OBSERVER = """(() => {
  window.__loading = { seen: false, removed: false };
  document.addEventListener('DOMContentLoaded', () => {
    const stage = document.getElementById('stageCanvas');
    if (!stage) return;
    const check = () => {
      const el = document.getElementById('stageLoading');
      if (el) window.__loading.seen = true;
      else if (window.__loading.seen) window.__loading.removed = true;
    };
    new MutationObserver(check).observe(stage, { childList: true, subtree: true });
    check();
  });
  return true;
})()"""

# JS: count real GL draw calls (includes the shadow-map pass, unlike
# renderer.info.render.calls which only counts the main pass)
GL_COUNTER = """(() => {
  const S = (window.__glcount = { calls: 0 });
  const orig = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (type) {
    const ctx = orig.apply(this, arguments);
    if (ctx && (type === 'webgl2' || type === 'webgl') && !ctx.__counted) {
      ctx.__counted = true;
      ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced', 'drawRangeElements'].forEach((n) => {
        const fn = ctx[n];
        if (typeof fn === 'function') ctx[n] = function () { S.calls++; return fn.apply(ctx, arguments); };
      });
    }
    return ctx;
  };
  return true;
})()"""

# JS: wrap renderer.render — frame counter, per-frame info draws, GL draws
# (shadow pass visible in the latter), frame timestamps and durations
WRAP_RENDER_GL = """() => {
  const r = window.__mawar.renderer;
  if (r.__wrapped) return false;
  const orig = r.render.bind(r);
  window.__renderCount = 0;
  window.__frameCalls = [];
  window.__frameGL = [];
  window.__frameTimes = [];
  window.__frameDur = [];
  r.__wrapped = true;
  r.render = function (s, c) {
    const g0 = window.__glcount ? window.__glcount.calls : 0;
    const t0 = performance.now();
    const n = orig(s, c);
    const t1 = performance.now();
    window.__renderCount++;
    window.__frameCalls.push(r.info.render.calls);
    window.__frameGL.push(window.__glcount ? window.__glcount.calls - g0 : null);
    window.__frameTimes.push(t1);
    window.__frameDur.push(t1 - t0);
    return n;
  };
  return true;
}"""


class Check:
    """Tiny collector so each test prints one line per assertion."""

    def __init__(self, name):
        self.name = name
        self.failures = []

    def ok(self, cond, label, detail=""):
        if cond:
            print("  PASS  %s" % label)
        else:
            print("  FAIL  %s  %s" % (label, detail))
            self.failures.append(label + (" " + str(detail) if detail else ""))
        return bool(cond)

    @property
    def passed(self):
        return not self.failures
