"""Find the catala binary and read what it prints.

Catala usually lives in an opam switch that is not on PATH, so a bare
`shutil.which("catala")` misses it and every conformance script used to
print "CATALA SKIP" and still exit 0. Order: $HABEAS_CATALA, PATH, then
an opam switch, the one with the version in .catala-version if there is one.

Set HABEAS_REQUIRE_CATALA=1 (CI does) to make a missing binary an error
instead of a skip.
"""

import glob
import json
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction


def find_catala():
    explicit = os.environ.get("HABEAS_CATALA")
    if explicit:
        if not os.path.exists(explicit):
            sys.exit(f"HABEAS_CATALA={explicit} does not exist")
        return explicit
    found = shutil.which("catala")
    if not found:
        with open(os.path.join(os.path.dirname(__file__), "..", ".catala-version")) as f:
            package = f"../.opam-switch/packages/catala.{f.read().strip()}"
        found = min(glob.glob(os.path.expanduser("~/.opam/*/bin/catala")), default=None,
                    key=lambda p: (not os.path.exists(os.path.join(os.path.dirname(p), package)), p))
    if not found and os.environ.get("HABEAS_REQUIRE_CATALA") == "1":
        sys.exit("catala not found and HABEAS_REQUIRE_CATALA=1. "
                 "Install the version in .catala-version with opam, or set HABEAS_CATALA.")
    return found


_NUMBER_RE = re.compile(r"-?\d+(\.\d+)?(/\d+)?")


def parse_output(raw):
    """Parse `catala interpret -F json` output, with numbers as JSON numbers.

    Catala 1.3.2 prints every number as a string, and decimals as exact
    fractions ("644574/5" for 128914.8); 1.1.0 printed plain numbers. Catala
    has no text type, so a string that is all digits can only be a number.
    Dates and enum cases never match. Any output that cannot be read, a number
    too large for a float included, is a ValueError.
    """
    def convert(v):
        if isinstance(v, dict):
            return {k: convert(x) for k, x in v.items()}
        if isinstance(v, list):
            return [convert(x) for x in v]
        if isinstance(v, str) and _NUMBER_RE.fullmatch(v):
            num, _, den = v.partition("/")
            try:
                return float(Fraction(num) / int(den or 1))
            except ArithmeticError as e:  # too large, or a zero denominator
                raise ValueError(f"number out of range: {v[:40]}") from e
        return v
    return convert(json.loads(raw))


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
    return parse_output(proc.stdout)
