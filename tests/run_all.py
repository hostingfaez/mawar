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

import test_aud01_escape
import test_aud02_fallback
import test_aud03_contrast
import test_aud05_dialog
import test_collision
import test_perf
import test_stairs
import test_vis
import test_vis02

MODULES = [
    test_aud01_escape,
    test_aud02_fallback,
    test_aud03_contrast,
    test_aud05_dialog,
    test_collision,
    test_stairs,
    test_perf,
    test_vis,
    test_vis02,
]

HOST, PORT = "127.0.0.1", 8177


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

    results = []
    try:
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
    finally:
        if proc:
            proc.terminate()

    print("\n================ SUMMARY ================")
    failed = 0
    for name, chk in results:
        status = "PASS" if chk.passed else "FAIL"
        print("%-28s %s" % (name, status))
        if not chk.passed:
            failed += 1
            for f in getattr(chk, "failures", []):
                print("    - %s" % f)
    total = len(results)
    print("%d/%d test modules passed" % (total - failed, total))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
