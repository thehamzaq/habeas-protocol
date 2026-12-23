"""Conformance test for difc_third_party_disclosure: the Python reference
evaluator against fixed cases, then the Catala module's own tests."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from _catala import run_module_tests  # noqa: E402

from difc_third_party_disclosure_eval import (  # noqa: E402
    third_party_disclosure_gates,
)


TRACE_07_NPH_GATES = [
    {"element": "NPE_WrongEstablished", "made_out": True},
    {"element": "NPE_RespondentMixedUp", "made_out": True},
    {"element": "NPE_PossessesInformation", "made_out": True},
    {"element": "NPE_DisclosureNecessaryInInterestsOfJustice", "made_out": True},
]
TRACE_07_BT_GATES = [
    {"element": "BTE_TracingClaimAsserted", "made_out": True},
    {"element": "BTE_HoldsTraceableProceeds", "made_out": True},
    {"element": "BTE_DisclosureNecessaryForTracing", "made_out": True},
]
TRACE_07_RDC_GATES = [
    {"rdc_condition": "RDC_LikelyToSupportOrAffect", "made_out": True},
    {"rdc_condition": "RDC_NecessaryToDisposeOrSaveCosts", "made_out": True},
]
RDC_FAILS_GATES = [
    {"rdc_condition": "RDC_LikelyToSupportOrAffect", "made_out": True},
    {"rdc_condition": "RDC_NecessaryToDisposeOrSaveCosts", "made_out": False},
]


NO_ROUTE = (
    [{"element": "NPE_WrongEstablished", "made_out": True}],
    [{"element": "BTE_TracingClaimAsserted", "made_out": True}],
    RDC_FAILS_GATES,
)

# In every "one route fails" case below the other two routes are made out,
# so the order stays grantable while all_gates_satisfied is false.
GATE_CASES = [
    {
        "label": "synthetic: Norwich Pharmacal alone, no tracing claim, no proceedings",
        "args": (TRACE_07_NPH_GATES, [], []),
        "expected_grantable": True,
        "expected_all_gates": False,
    },
    {
        "label": "synthetic: no route complete, order not grantable",
        "args": NO_ROUTE,
        "expected_grantable": False,
        "expected_all_gates": False,
    },
    {
        "label": "trace-07 — Techteryx v IG (all gates satisfied)",
        "args": (TRACE_07_NPH_GATES, TRACE_07_BT_GATES, TRACE_07_RDC_GATES),
        "expected_grantable": True,
        "expected_all_gates": True,
    },
    {
        "label": "synthetic — RDC 28.52 fails; the other two still ground the order",
        "args": (TRACE_07_NPH_GATES, TRACE_07_BT_GATES, RDC_FAILS_GATES),
        "expected_grantable": True,
        "expected_all_gates": False,
    },
    {
        "label": "synthetic — empty NPh list fails that route; the other two still ground the order",
        "args": ([], TRACE_07_BT_GATES, TRACE_07_RDC_GATES),
        "expected_grantable": True,
        "expected_all_gates": False,
    },
    {
        "label": "synthetic — duplicate NPh element pleadings still pass",
        "args": (TRACE_07_NPH_GATES + [TRACE_07_NPH_GATES[0]],
                 TRACE_07_BT_GATES, TRACE_07_RDC_GATES),
        "expected_grantable": True,
        "expected_all_gates": True,
    },
    {
        "label": "synthetic — over-pleaded NPh (5 entries with all 4 distinct made out)",
        "args": (TRACE_07_NPH_GATES + [
            {"element": "NPE_WrongEstablished", "made_out": True}
        ], TRACE_07_BT_GATES, TRACE_07_RDC_GATES),
        "expected_grantable": True,
        "expected_all_gates": True,
    },
    {
        "label": "synthetic — 4 entries all of one element fail that route; the other two still ground the order",
        "args": ([{"element": "NPE_WrongEstablished", "made_out": True}] * 4,
                 TRACE_07_BT_GATES, TRACE_07_RDC_GATES),
        "expected_grantable": True,
        "expected_all_gates": False,
    },
]


def main():
    fails = 0

    for c in GATE_CASES:
        out = third_party_disclosure_gates(*c["args"])
        if (out["order_grantable"] == c["expected_grantable"]
                and out["all_gates_satisfied"] == c["expected_all_gates"]):
            print(f"  PY-OK  {c['label']}: order_grantable={out['order_grantable']}")
        else:
            fails += 1
            print(f"  PY-FAIL {c['label']}: {out}")

    fails += run_module_tests(HERE / "difc_third_party_disclosure.catala_en")
    if fails:
        print(f"\nFAIL — {fails}")
        sys.exit(1)
    print("\nOK")


if __name__ == "__main__":
    main()
