"""
Conformance test for difc_practice_direction_4_2017.

Checks `outstanding_arbitration_costs` against figures from the
#[test] scopes, then runs those scopes. tests/differential_tests.py
compares the two implementations directly on the same inputs.
"""

import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from _catala import run_module_tests  # noqa: E402

from difc_practice_direction_4_2017_eval import (  # noqa: E402
    outstanding_arbitration_costs,
    quantize_award,
)


# Catala-mirror cases (lifted from the .catala_en #[test] scopes).
CATALA_MIRROR_CASES = [
    {
        "label": "[catala-mirror] PaidOnTime — 14 days = deadline → not in breach",
        "claim": {
            "reasonable_costs_aed": "95982.26",
            "discount_rate": "0.80",
            "deadline_days": "14.0",
            "days_paid_after_order": "14.0",
            "simple_interest_rate": "0.09",
        },
        "expected_in_breach": False,
        "expected_interest": Decimal("0"),
    },
    {
        "label": "[catala-mirror] Unpaid61Days: in breach, 61 days accrued from order date",
        "claim": {
            "reasonable_costs_aed": "95982.26",
            "discount_rate": "0.80",
            "deadline_days": "14.0",
            "days_paid_after_order": "61.0",
            "simple_interest_rate": "0.09",
        },
        "expected_in_breach": True,
        "expected_days_accrued": Decimal("61.0"),
        # 76785.808 × 0.09 × 61/365 = 1154.94 (matches trace-02 day 61)
        "expected_interest_quantized": Decimal("1154.94"),
        "expected_principal_quantized": Decimal("76785.81"),
    },
    {
        "label": "[catala-mirror] OneDayLate: day 15, interest from order date",
        "claim": {
            "reasonable_costs_aed": "95982.26",
            "discount_rate": "0.80",
            "deadline_days": "14.0",
            "days_paid_after_order": "15.0",
            "simple_interest_rate": "0.09",
        },
        "expected_in_breach": True,
        "expected_days_accrued": Decimal("15.0"),
        "expected_interest_quantized": Decimal("284.00"),
    },
    {
        "label": "[catala-mirror] EIBOR pre-effective-date regime (3.5% rate)",
        "claim": {
            "reasonable_costs_aed": "95982.26",
            "discount_rate": "0.80",
            "deadline_days": "14.0",
            "days_paid_after_order": "61.0",
            "simple_interest_rate": "0.035",
        },
        "expected_in_breach": True,
        "expected_days_accrued": Decimal("61.0"),
    },
]


def main():
    fails = 0

    # Catala-mirror tests on outstanding_arbitration_costs.
    for case in CATALA_MIRROR_CASES:
        out = outstanding_arbitration_costs(case["claim"])
        ok = out["in_breach"] == case["expected_in_breach"]
        if "expected_interest" in case:
            ok = ok and out["interest_aed"] == case["expected_interest"]
        if "expected_days_accrued" in case:
            ok = ok and out["days_accrued"] == case["expected_days_accrued"]
        if "expected_interest_quantized" in case:
            ok = ok and quantize_award(out)["interest_aed"] == case["expected_interest_quantized"]
        if "expected_principal_quantized" in case:
            q = quantize_award(out)
            ok = ok and q["principal_aed"] == case["expected_principal_quantized"]
        if ok:
            print(f"  PY-OK  {case['label']}")
        else:
            fails += 1
            print(f"  PY-FAIL {case['label']}: {out}")

    fails += run_module_tests(HERE / "difc_practice_direction_4_2017.catala_en")

    if fails:
        print(f"\nFAIL — {fails}")
        sys.exit(1)
    print("\nOK")


if __name__ == "__main__":
    main()
