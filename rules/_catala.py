"""Locate the catala binary for the conformance scripts.

Catala usually lives in an opam switch that is not on PATH, so a bare
`shutil.which("catala")` misses it and every conformance script used to
print "CATALA SKIP" and still exit 0. Order: $HABEAS_CATALA, PATH, then
the default opam switch.

Set HABEAS_REQUIRE_CATALA=1 (CI does) to make a missing binary an error
instead of a skip.
"""

import glob
import json
import os
import shutil
import subprocess
import sys


def find_catala():
    explicit = os.environ.get("HABEAS_CATALA")
    if explicit:
        if not os.path.exists(explicit):
            sys.exit(f"HABEAS_CATALA={explicit} does not exist")
        return explicit
    found = shutil.which("catala")
    if not found:
        candidates = sorted(glob.glob(os.path.expanduser("~/.opam/*/bin/catala")))
        found = candidates[0] if candidates else None
    if not found and os.environ.get("HABEAS_REQUIRE_CATALA") == "1":
        sys.exit("catala not found and HABEAS_REQUIRE_CATALA=1. "
                 "Install with `opam install catala.1.1.0` or set HABEAS_CATALA.")
    return found


def run_module_tests(path):
    """Interpret every #[test] scope in one .catala_en file.

    Prints the result and returns the number of failures (0 or 1), so a
    conformance script can add it to its own count.
    """
    catala = find_catala()
    if not catala:
        print("  CATALA SKIP (binary not found; see rules/_catala.py)")
        return 0
    proc = subprocess.run([catala, "interpret", "--no-stdlib", str(path)],
                          capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        print(f"  CATALA-FAIL\n{proc.stderr}")
        return 1
    print("  CATALA-OK  (#[test] scopes pass)")
    return 0


def run_scope(path, scope, inputs):
    """Run one scope on JSON inputs, the way the API does.

    Returns the parsed output, or raises ValueError with Catala's message
    when the module rejects the inputs (a failed assertion, a bad enum).
    """
    catala = find_catala()
    if not catala:
        sys.exit("catala not found; see rules/_catala.py")
    proc = subprocess.run(
        [catala, "interpret", "-F", "json", "--no-stdlib",
         f"--scope={scope}", "--input=-", str(path)],
        input=json.dumps(inputs), capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise ValueError(proc.stderr.strip())
    return json.loads(proc.stdout)
