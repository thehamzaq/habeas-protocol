"""Conformance test for english_contract_interpretation.

Checks `wood_v_capita` against expected limbs, then runs the #[test]
scopes of the Catala module. tests/differential_tests.py compares the
two implementations directly on the same inputs.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from _catala import run_module_tests  # noqa: E402

from english_contract_interpretation_eval import wood_v_capita  # noqa: E402


WV_CASES = [
    {
        "label": "wood_v_capita: plain meaning carries (trace-05 facts)",
        "evidence": {
            "clauses_unambiguously_aligned": True,
            "common_sense_supports_one_reading": True,
            "factual_matrix_signal": "Supports",
        },
        "expected_limb": "PlainMeaningCarries",
    },
    {
        "label": "wood_v_capita: BCS carries on common-sense + matrix supports",
        "evidence": {
            "clauses_unambiguously_aligned": False,
            "common_sense_supports_one_reading": True,
            "factual_matrix_signal": "Supports",
        },
        "expected_limb": "BusinessCommonSenseCarries",
    },
    {
        "label": "wood_v_capita: BCS carries on common-sense alone (matrix silent)",
        "evidence": {
            "clauses_unambiguously_aligned": False,
            "common_sense_supports_one_reading": True,
            "factual_matrix_signal": "Silent",
        },
        "expected_limb": "BusinessCommonSenseCarries",
    },
    {
        "label": "wood_v_capita: matrix contradicts → ambiguous (cs alone insufficient)",
        "evidence": {
            "clauses_unambiguously_aligned": False,
            "common_sense_supports_one_reading": True,
            "factual_matrix_signal": "Contradicts",
        },
        "expected_limb": "GenuinelyAmbiguous",
    },
    {
        "label": "wood_v_capita: BCS carries on matrix alone (cs silent)",
        "evidence": {
            "clauses_unambiguously_aligned": False,
            "common_sense_supports_one_reading": False,
            "factual_matrix_signal": "Supports",
        },
        "expected_limb": "BusinessCommonSenseCarries",
    },
    {
        "label": "wood_v_capita: ambiguous (cs=false, matrix=Silent)",
        "evidence": {
            "clauses_unambiguously_aligned": False,
            "common_sense_supports_one_reading": False,
            "factual_matrix_signal": "Silent",
        },
        "expected_limb": "GenuinelyAmbiguous",
    },
]


def main():
    fails = 0

    for c in WV_CASES:
        out = wood_v_capita(c["evidence"])
        if out["limb"] == c["expected_limb"]:
            print(f"  PY-OK  {c['label']}: limb={out['limb']}")
        else:
            fails += 1
            print(f"  PY-FAIL {c['label']}: {out}")

    fails += run_module_tests(HERE / "english_contract_interpretation.catala_en")
    if fails:
        print(f"\nFAIL — {fails}")
        sys.exit(1)
    print("\nOK")


if __name__ == "__main__":
    main()
