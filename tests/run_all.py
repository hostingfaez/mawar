"""Mawar regression suite runner.

Usage (from the repo root):

    py -3.11 tests\\run_all.py

Starts a local server on 127.0.0.1:8177 if none is running, runs every
test module, prints one line per assertion and a summary, and exits
non-zero when anything fails. Requires Python 3.11, playwright (pip) and
a Chrome channel for Playwright.
"""

import os
import socket
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import helpers
import test_aud01_escape
import test_aud02_fallback
import test_aud03_contrast
import test_aud05_dialog
import test_chairs
import test_collision
import test_furniture_fixes
import test_perf
import test_perf10
import test_stairs
import test_vis
import test_vis02

MODULES = [
    test_aud01_escape,
    test_aud02_fallback,
    test_aud03_contrast,
    test_aud05_dialog,
    test_chairs,
    test_collision,
    test_furniture_fixes,
    test_stairs,
    test_perf,
    test_vis,
    test_vis02,
    test_perf10,
]

HOST, PORT = "127.0.0.1", 8177
BASE_URL = "http://%s:%d/" % (HOST, PORT)
# PERF-10: --variants runs the complete suite against each supported
# rendering path (A/B/C). The default invocation still runs the plain
# URL (accepted Variant A baseline) only.
VARIANT_PASSES = [
    ("A ?batch=off", BASE_URL + "?batch=off"),
    ("B ?batch=floor", BASE_URL + "?batch=floor"),
    ("C ?batch=zone", BASE_URL + "?batch=zone"),
]


def server_running():
    try:
        with urllib.request.urlopen("http://%s:%d/" % (HOST, PORT), timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def main():
    proc = None
    if not server_running():
        print("starting local server on %s:%d ..." % (HOST, PORT))
        proc = subprocess.Popen(
            [sys.executable, "-m", "http.server", str(PORT), "--bind", HOST],
            cwd=REPO,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(50):
            if server_running():
                break
            time.sleep(0.1)
        if not server_running():
            print("FATAL: could not start the server")
            if proc:
                proc.terminate()
            sys.exit(2)

    all_variants = "--variants" in sys.argv[1:]
    passes = VARIANT_PASSES if all_variants else [("default", helpers.URL)]
    all_failed = 0
    all_total = 0
    try:
        for pass_label, pass_url in passes:
            if all_variants:
                print("\n########## VARIANT PASS: %s ##########" % pass_label)
            helpers.URL = pass_url
            for mod in MODULES:
                if hasattr(mod, "URL"):
                    mod.URL = pass_url
            results = []
            for mod in MODULES:
                print("\n=== %s ===" % mod.__name__)
                try:
                    results.append((mod.__name__, mod.run()))
                except Exception as e:  # noqa: BLE001
                    import traceback

                    traceback.print_exc()
                    results.append(
                        (
                            mod.__name__,
                            type("X", (), {"passed": False, "failures": [str(e)]}),
                        )
                    )
            print("\n================ SUMMARY (%s) ================" % pass_label)
            failed = 0
            for name, chk in results:
                status = "PASS" if chk.passed else "FAIL"
                print("%-28s %s" % (name, status))
                if not chk.passed:
                    failed += 1
                    for f in getattr(chk, "failures", []):
                        print("    - %s" % f)
            total = len(results)
            print(
                "%d/%d test modules passed (%s)" % (total - failed, total, pass_label)
            )
            all_failed += failed
            all_total += total
    finally:
        if proc:
            proc.terminate()

    if all_variants:
        print(
            "\nTOTAL across %d variant passes: %d/%d test module runs passed"
            % (len(passes), all_total - all_failed, all_total)
        )
    sys.exit(1 if all_failed else 0)


if __name__ == "__main__":
    main()
