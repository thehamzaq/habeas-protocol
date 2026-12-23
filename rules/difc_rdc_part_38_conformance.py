"""
Conformance test for the difc_rdc_part_38 module:
  spec  = rules/difc_rdc_part_38.catala_en
  impl  = rules/difc_rdc_part_38_eval.py
  goal  = Python eval gives the expected result on canonical inputs, and the
          Catala module's own #[test] scopes pass (random-input comparison of
          the two is in tests/differential_tests.py)

Canonical inputs are taken from the #[test] scope inside the .catala_en file
and from spike/trace-01 (the headline trace). If the two evaluators
disagree on any of these, the Python evaluator has drifted from the
Catala spec and the module is unsafe to use.

Run:
    python3 rules/difc_rdc_part_38_conformance.py

Exit code 0 on success, 1 on disagreement.

This is the BLOCKING conformance test. CI runs it. The drift checker
(scripts/check_rule_drift.py) is informational; this is a hard gate.
"""

import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from _catala import run_module_tests  # noqa: E402

from difc_rdc_part_38_eval import assess_standard_basis  # noqa: E402


CASES = [
    {
        "label": "RDC 38 #[test] scope (synthetic)",
        "claim": {
            "hours_worked": "24.00",
            "hourly_rate_aed": "250.00",
            "reasonable_disbursements_aed": "1121.75",
        },
        "expected": {
            "professional_time_aed": Decimal("6000.00"),
            "disbursements_aed": Decimal("1121.75"),
            "total_aed": Decimal("7121.75"),
        },
    },
    {
        "label": "trace-01 — Atul Dhawan v Ramzi El Jaouhari (CFI 058/2024)",
        "claim": {
            "hours_worked": "3",
            "hourly_rate_aed": "2000",
            "reasonable_disbursements_aed": "1121.75",
        },
        "expected": {
            "professional_time_aed": Decimal("6000"),
            "disbursements_aed": Decimal("1121.75"),
            "total_aed": Decimal("7121.75"),
        },
    },
]


def run_python(case):
    out = assess_standard_basis(case["claim"])
    return {k: Decimal(str(v)) for k, v in out.items()}


def main():
    fails = 0
    for case in CASES:
        py = run_python(case)
        ok = all(py[k] == case["expected"][k] for k in case["expected"])
        if ok:
            print(f"  PY-OK  {case['label']}")
        else:
            fails += 1
            print(f"  PY-FAIL {case['label']}")
            for k, v in case["expected"].items():
                print(f"    expected {k} = {v}, got {py[k]}")

    fails += run_module_tests(HERE / "difc_rdc_part_38.catala_en")

    if fails:
        print(f"\nFAIL — {fails} conformance failure(s)")
        sys.exit(1)
    print("\nOK — all conformance cases pass")


if __name__ == "__main__":
    main()
